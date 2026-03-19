import asyncio
import subprocess
import sys
from pathlib import Path
from datetime import datetime


class PipelineRunner:
    def __init__(self, manager, upload_dir, results_dir):
        self.manager = manager
        self.upload_dir = Path(upload_dir)
        self.results_dir = Path(results_dir)
        self.root_dir = Path(__file__).parent.parent
        
    async def run(self):
        """Run the complete pipeline"""
        try:
            await self.manager.broadcast_log("=" * 60)
            await self.manager.broadcast_log("DETECTRA PIPELINE STARTED")
            await self.manager.broadcast_log("=" * 60)
            
            # Stage 1: Markov
            await self.run_markov()
            
            # Stage 2: BFS
            await self.run_bfs()
            
            # Stage 3: BGLR
            await self.run_bglr()
            
            await self.manager.broadcast_log("=" * 60)
            await self.manager.broadcast_log("PIPELINE COMPLETED SUCCESSFULLY")
            await self.manager.broadcast_log("=" * 60)
            
        except Exception as e:
            await self.manager.broadcast_log(f"PIPELINE ERROR: {str(e)}")
            await self.manager.broadcast_status("error", "failed")
    
    async def run_markov(self):
        """Run Markov model"""
        await self.manager.broadcast_status("markov", "running")
        await self.manager.broadcast_log("\n[STAGE 1/3] Starting Markov Model...")
        
        try:
            # Copy uploaded CSV to root directory for Markov script
            uploaded_csv = self.upload_dir / "synthetic_mule_transactions.csv"
            root_csv = self.root_dir / "synthetic_mule_transactions.csv"
            
            if uploaded_csv.exists():
                import shutil
                shutil.copy(uploaded_csv, root_csv)
                await self.manager.broadcast_log(f"[MARKOV] Copied CSV to {root_csv}")
            else:
                raise FileNotFoundError(f"Uploaded CSV not found at {uploaded_csv}")
            
            # Run Markov script
            markov_script = self.root_dir / "MARKOV" / "markow_2nd.py"
            
            process = await asyncio.create_subprocess_exec(
                sys.executable, str(markov_script),
                cwd=str(self.root_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            # Stream output
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                try:
                    message = line.decode('utf-8', errors='replace').strip()
                except:
                    message = line.decode('latin-1', errors='replace').strip()
                if message:
                    await self.manager.broadcast_log(f"[MARKOV] {message}")
            
            await process.wait()
            
            if process.returncode == 0:
                # Move output to results
                src = self.root_dir / "markov_steady_states.csv"
                dst = self.results_dir / "markov_steady_states.csv"
                if src.exists():
                    import shutil
                    shutil.copy(src, dst)  # Copy instead of rename to keep original
                
                await self.manager.broadcast_log("[MARKOV] Completed successfully")
                await self.manager.broadcast_status("markov", "completed")
            else:
                stderr = await process.stderr.read()
                try:
                    error_msg = stderr.decode('utf-8', errors='replace').strip()
                except:
                    error_msg = stderr.decode('latin-1', errors='replace').strip()
                await self.manager.broadcast_log(f"[MARKOV] Error: {error_msg}")
                raise Exception(f"Markov failed: {error_msg}")
                
        except Exception as e:
            await self.manager.broadcast_log(f"[MARKOV] Failed: {str(e)}")
            await self.manager.broadcast_status("markov", "failed")
            raise
    
    async def run_bfs(self):
        """Run BFS analysis"""
        await self.manager.broadcast_status("bfs", "running")
        await self.manager.broadcast_log("\n[STAGE 2/3] Starting BFS Analysis...")
        
        try:
            # Ensure markov results are in root directory
            markov_csv = self.results_dir / "markov_steady_states.csv"
            root_markov = self.root_dir / "markov_steady_states.csv"
            
            if markov_csv.exists() and not root_markov.exists():
                import shutil
                shutil.copy(markov_csv, root_markov)
                await self.manager.broadcast_log(f"[BFS] Copied Markov results to {root_markov}")
            
            bfs_script = self.root_dir / "BFS" / "bfs2.py"
            
            process = await asyncio.create_subprocess_exec(
                sys.executable, str(bfs_script),
                cwd=str(self.root_dir),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                try:
                    message = line.decode('utf-8', errors='replace').strip()
                except:
                    message = line.decode('latin-1', errors='replace').strip()
                if message:
                    await self.manager.broadcast_log(f"[BFS] {message}")
            
            await process.wait()
            
            if process.returncode == 0:
                # Move outputs to results
                for filename in ["bfs_transaction_paths.csv", "bfs_chain_summary.csv", "bfs_evaluation.txt"]:
                    src = self.root_dir / filename
                    dst = self.results_dir / filename
                    if src.exists():
                        import shutil
                        shutil.copy(src, dst)  # Copy instead of rename
                
                await self.manager.broadcast_log("[BFS] Completed successfully")
                await self.manager.broadcast_status("bfs", "completed")
            else:
                stderr = await process.stderr.read()
                try:
                    error_msg = stderr.decode('utf-8', errors='replace').strip()
                except:
                    error_msg = stderr.decode('latin-1', errors='replace').strip()
                await self.manager.broadcast_log(f"[BFS] Error: {error_msg}")
                raise Exception(f"BFS failed: {error_msg}")
                
        except Exception as e:
            await self.manager.broadcast_log(f"[BFS] Failed: {str(e)}")
            await self.manager.broadcast_status("bfs", "failed")
            raise
    
    async def run_bglr(self):
        """Run BGLR model"""
        await self.manager.broadcast_status("bglr", "running")
        await self.manager.broadcast_log("\n[STAGE 3/3] Starting BGLR Model...")
        
        try:
            bglr_script = self.root_dir / "BGLR2" / "run_pipeline.py"
            
            # Prepare arguments
            tx_csv = self.results_dir / "bfs_transaction_paths.csv"
            summary_csv = self.results_dir / "bfs_chain_summary.csv"
            output_dir = self.results_dir
            
            process = await asyncio.create_subprocess_exec(
                sys.executable, str(bglr_script),
                "--tx_csv", str(tx_csv),
                "--summary_csv", str(summary_csv),
                "--output_dir", str(output_dir),
                "--epochs", "50",
                "--method", "hdbscan",
                cwd=str(self.root_dir / "BGLR2"),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE
            )
            
            while True:
                line = await process.stdout.readline()
                if not line:
                    break
                try:
                    message = line.decode('utf-8', errors='replace').strip()
                except:
                    message = line.decode('latin-1', errors='replace').strip()
                if message:
                    await self.manager.broadcast_log(f"[BGLR] {message}")
            
            await process.wait()
            
            if process.returncode == 0:
                await self.manager.broadcast_log("[BGLR] Completed successfully")
                await self.manager.broadcast_status("bglr", "completed")
            else:
                stderr = await process.stderr.read()
                try:
                    error_msg = stderr.decode('utf-8', errors='replace').strip()
                except:
                    error_msg = stderr.decode('latin-1', errors='replace').strip()
                await self.manager.broadcast_log(f"[BGLR] Error: {error_msg}")
                raise Exception(f"BGLR failed: {error_msg}")
                
        except Exception as e:
            await self.manager.broadcast_log(f"[BGLR] Failed: {str(e)}")
            await self.manager.broadcast_status("bglr", "failed")
            raise
