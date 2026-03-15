"""
Stage 3 — GNN Encoder + BGLR Contrastive Training
Architecture: GraphSAGE backbone + projection head.
Loss: Bootstrap-style (BGRL) — no negative pairs needed, suitable for small datasets.
Falls back to NT-Xent (SimCLR-style) if preferred.
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv, global_mean_pool, global_max_pool
from torch_geometric.data import Data, Batch
from torch_geometric.loader import DataLoader
from typing import List, Tuple, Optional
import copy


# ─── GNN Encoder ─────────────────────────────────────────────────────────────

class ChainGNNEncoder(nn.Module):
    """
    GraphSAGE encoder that produces a fixed-size embedding for a chain graph.
    Node features → message passing → global pooling → graph embedding.
    """

    def __init__(
        self,
        node_in_dim: int,      # len(NODE_FEAT_COLS) = 12
        edge_in_dim: int,      # len(EDGE_FEAT_COLS)  = 5
        graph_in_dim: int,     # len(GRAPH_FEAT_COLS)  = 7
        hidden_dim: int = 128,
        embed_dim: int = 64,
        num_layers: int = 3,
        dropout: float = 0.3,
    ):
        super().__init__()
        self.dropout = dropout

        # Node feature projection
        self.node_proj = nn.Linear(node_in_dim, hidden_dim)

        # Edge feature projection (added to node embeddings at each layer)
        self.edge_proj = nn.Linear(edge_in_dim, hidden_dim)

        # GraphSAGE layers
        self.convs = nn.ModuleList()
        self.norms = nn.ModuleList()
        for i in range(num_layers):
            in_ch = hidden_dim
            self.convs.append(SAGEConv(in_ch, hidden_dim))
            self.norms.append(nn.LayerNorm(hidden_dim))

        # Graph-level feature fusion (summary stats concatenated after pooling)
        pool_dim = hidden_dim * 2      # mean + max pooling concatenated
        self.graph_proj = nn.Linear(graph_in_dim, hidden_dim // 2)

        # Final MLP head → embedding
        self.mlp = nn.Sequential(
            nn.Linear(pool_dim + hidden_dim // 2, hidden_dim),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim, embed_dim),
        )

    def forward(self, data: Data) -> torch.Tensor:
        x, edge_index = data.x, data.edge_index
        ea  = data.edge_attr   # [E, edge_in_dim]
        gf  = data.graph_feat  # [graph_in_dim] or [B, graph_in_dim]
        batch = data.batch if hasattr(data, "batch") and data.batch is not None \
                else torch.zeros(x.size(0), dtype=torch.long, device=x.device)

        # Project node features
        h = F.relu(self.node_proj(x))

        # GraphSAGE message passing
        for conv, norm in zip(self.convs, self.norms):
            h = conv(h, edge_index)
            h = norm(h)
            h = F.relu(h)
            h = F.dropout(h, p=self.dropout, training=self.training)

        # Pooling: mean + max → concatenate
        h_mean = global_mean_pool(h, batch)   # [B, hidden_dim]
        h_max  = global_max_pool(h, batch)    # [B, hidden_dim]
        h_pool = torch.cat([h_mean, h_max], dim=-1)  # [B, 2*hidden_dim]

        # Graph-level features (PyG concatentates them when batching 1D tensors, so they become [B*graph_in_dim])
        gf = gf.view(-1, self.graph_proj.in_features) # Reshape to [B, graph_in_dim]
        gf_proj = F.relu(self.graph_proj(gf))  # [B, hidden_dim//2]

        # Fuse and project to embedding
        fused = torch.cat([h_pool, gf_proj], dim=-1)
        emb   = self.mlp(fused)                # [B, embed_dim]
        return emb


# ─── Projection head (used only during training) ──────────────────────────────

class ProjectionHead(nn.Module):
    def __init__(self, embed_dim: int = 64, proj_dim: int = 32):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(embed_dim, embed_dim),
            nn.ReLU(),
            nn.Linear(embed_dim, proj_dim),
        )

    def forward(self, x):
        return self.net(x)


# ─── BGRL-style Bootstrap Loss ────────────────────────────────────────────────

def bootstrap_loss(z_online: torch.Tensor, z_target: torch.Tensor) -> torch.Tensor:
    """
    BGRL loss: cosine similarity between online and stop-grad target projections.
    No negative pairs — stable on small financial datasets.
    """
    z_online = F.normalize(z_online, dim=-1)
    z_target = F.normalize(z_target.detach(), dim=-1)
    return (2 - 2 * (z_online * z_target).sum(dim=-1)).mean()


# ─── NT-Xent (SimCLR) Loss — alternative ──────────────────────────────────────

def nt_xent_loss(z1: torch.Tensor, z2: torch.Tensor, temperature: float = 0.5) -> torch.Tensor:
    """
    Contrastive loss with negative pairs. Use when batch size ≥ 64.
    """
    B = z1.size(0)
    z  = F.normalize(torch.cat([z1, z2], dim=0), dim=-1)  # [2B, D]
    sim = torch.mm(z, z.T) / temperature                   # [2B, 2B]

    # Positives: (i, i+B) and (i+B, i)
    pos_mask = torch.zeros(2*B, 2*B, dtype=torch.bool, device=z.device)
    idx = torch.arange(B, device=z.device)
    pos_mask[idx, idx + B] = True
    pos_mask[idx + B, idx] = True

    # Mask self-similarity
    diag_mask = torch.eye(2*B, dtype=torch.bool, device=z.device)
    sim.masked_fill_(diag_mask, float("-inf"))

    loss = -sim[pos_mask].view(2*B) + torch.logsumexp(sim, dim=-1)
    return loss.mean()


# ─── BGLR Model ───────────────────────────────────────────────────────────────

class BGLRModel(nn.Module):
    """
    Full BGLR model.
    Online network: encoder + projection head (trained).
    Target network: EMA copy of encoder (no gradient).
    """

    def __init__(
        self,
        node_in_dim: int = 12,
        edge_in_dim: int = 5,
        graph_in_dim: int = 7,
        hidden_dim: int = 128,
        embed_dim: int = 64,
        proj_dim: int = 32,
        num_layers: int = 3,
        dropout: float = 0.3,
        ema_decay: float = 0.996,
        loss_type: str = "bootstrap",  # "bootstrap" | "ntxent"
    ):
        super().__init__()
        self.ema_decay = ema_decay
        self.loss_type = loss_type

        enc_kwargs = dict(
            node_in_dim=node_in_dim,
            edge_in_dim=edge_in_dim,
            graph_in_dim=graph_in_dim,
            hidden_dim=hidden_dim,
            embed_dim=embed_dim,
            num_layers=num_layers,
            dropout=dropout,
        )

        # Online (trained)
        self.online_encoder    = ChainGNNEncoder(**enc_kwargs)
        self.online_projector  = ProjectionHead(embed_dim, proj_dim)

        # Target (EMA, not trained directly)
        self.target_encoder    = copy.deepcopy(self.online_encoder)
        self.target_projector  = copy.deepcopy(self.online_projector)
        for p in self.target_encoder.parameters():
            p.requires_grad_(False)
        for p in self.target_projector.parameters():
            p.requires_grad_(False)

    @torch.no_grad()
    def _update_target(self):
        """Exponential moving average update of target network."""
        for p_on, p_tgt in zip(
            list(self.online_encoder.parameters()) + list(self.online_projector.parameters()),
            list(self.target_encoder.parameters()) + list(self.target_projector.parameters()),
        ):
            p_tgt.data.mul_(self.ema_decay).add_(p_on.data, alpha=1 - self.ema_decay)

    def forward(self, view1: Data, view2: Data) -> torch.Tensor:
        # Online forward on both views
        z1_on = self.online_projector(self.online_encoder(view1))
        z2_on = self.online_projector(self.online_encoder(view2))

        if self.loss_type == "bootstrap":
            # Target forward (stop-grad)
            with torch.no_grad():
                z1_tgt = self.target_projector(self.target_encoder(view1))
                z2_tgt = self.target_projector(self.target_encoder(view2))
            loss = (bootstrap_loss(z1_on, z2_tgt) + bootstrap_loss(z2_on, z1_tgt)) / 2
        else:
            loss = nt_xent_loss(z1_on, z2_on)

        return loss

    @torch.no_grad()
    def embed(self, data: Data) -> torch.Tensor:
        """Produce final embedding (no projection head) for inference."""
        self.online_encoder.eval()
        return self.online_encoder(data)


# ─── Trainer ──────────────────────────────────────────────────────────────────

class BGLRTrainer:

    def __init__(
        self,
        model: BGLRModel,
        augmentor,          # stage2_augmentation.GraphAugmentor
        lr: float = 1e-3,
        weight_decay: float = 1e-4,
        device: str = "cpu",
    ):
        self.model     = model.to(device)
        self.augmentor = augmentor
        self.device    = device
        self.opt       = torch.optim.AdamW(
            [p for p in model.parameters() if p.requires_grad],
            lr=lr, weight_decay=weight_decay,
        )
        self.scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            self.opt, T_max=200, eta_min=1e-5)

    def _collate_pair(self, data_list: List[Data]) -> Tuple[Batch, Batch]:
        v1_list, v2_list = [], []
        for g in data_list:
            v1, v2 = self.augmentor.augment(g)
            v1_list.append(v1)
            v2_list.append(v2)
        return Batch.from_data_list(v1_list), Batch.from_data_list(v2_list)

    def train_epoch(self, data_list: List[Data], batch_size: int = 32) -> float:
        self.model.train()
        loader   = DataLoader(data_list, batch_size=batch_size, shuffle=True)
        total    = 0.0

        for batch in loader:
            # Build augmented pairs on-the-fly
            graphs   = batch.to_data_list()
            v1, v2   = self._collate_pair(graphs)
            v1, v2   = v1.to(self.device), v2.to(self.device)

            self.opt.zero_grad()
            loss = self.model(v1, v2)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            self.opt.step()

            if self.model.loss_type == "bootstrap":
                self.model._update_target()

            total += loss.item() * len(graphs)

        self.scheduler.step()
        return total / len(data_list)

    def fit(
        self,
        data_list: List[Data],
        epochs: int = 100,
        batch_size: int = 32,
        val_data: Optional[List[Data]] = None,
        save_path: str = "bglr_model.pt",
        patience: int = 15,
    ):
        best_loss, wait = float("inf"), 0

        for epoch in range(1, epochs + 1):
            loss = self.train_epoch(data_list, batch_size)
            lr   = self.opt.param_groups[0]["lr"]

            if epoch % 10 == 0:
                print(f"Epoch {epoch:4d}/{epochs} | loss={loss:.4f} | lr={lr:.6f}")

            if loss < best_loss:
                best_loss, wait = loss, 0
                torch.save(self.model.state_dict(), save_path)
            else:
                wait += 1
                if wait >= patience:
                    print(f"Early stop at epoch {epoch}")
                    break

        self.model.load_state_dict(torch.load(save_path, map_location=self.device))
        print(f"Training done. Best loss: {best_loss:.4f}")

    @torch.no_grad()
    def get_embeddings(self, data_list: List[Data], batch_size: int = 64) -> torch.Tensor:
        """Run inference and return all chain embeddings [N, embed_dim]."""
        self.model.eval()
        loader = DataLoader(data_list, batch_size=batch_size, shuffle=False)
        embs   = []
        for batch in loader:
            batch = batch.to(self.device)
            embs.append(self.model.embed(batch).cpu())
        return torch.cat(embs, dim=0)


# ─── Quick test ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    from stage2_augmentation import GraphAugmentor

    # Dummy data
    data_list = []
    for i in range(20):
        n = torch.randint(4, 12, (1,)).item()
        e = torch.randint(n, n * 2, (1,)).item()
        g = Data(
            x=torch.randn(n, 12),
            edge_index=torch.randint(0, n, (2, e)),
            edge_attr=torch.randn(e, 5),
            graph_feat=torch.randn(7),
            chain_id=f"chain_{i}",
            gt_mule_nodes=int(i < 10),
        )
        data_list.append(g)

    model   = BGLRModel()
    augmentor = GraphAugmentor()
    trainer = BGLRTrainer(model, augmentor, device="cpu")
    trainer.fit(data_list, epochs=20, batch_size=4, save_path="bglr_test.pt")
    embs = trainer.get_embeddings(data_list)
    print("Embeddings shape:", embs.shape)
