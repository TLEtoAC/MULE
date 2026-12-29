# DETECTRA explained — from a transaction CSV to an investigation

**DETECTRA helps an analyst decide which accounts to review first.** It looks for patterns such as money arriving and quickly leaving in several smaller payments. It gives each statement owner a risk score, flags scores that reach a cutoff and shows example payment paths for investigation.

A money mule is someone who moves money on another party’s behalf as part of illicit activity. A statement can show movement of money. It usually cannot establish the purpose of a payment, who controlled an account or what the owner knew. That is why the final decision belongs to an investigator.

This guide covers upload evaluation and the frozen models from commit [0ff2fec](https://github.com/TLEtoAC/MULE/commit/0ff2fec6fa62d4338f53e5c173fe46fdf6b0cfd8). The examples below use invented amounts and scores. The evaluation section uses saved synthetic benchmark results.

**Reading guide** · [Flow](#1-the-complete-flow) · [Example](#2-follow-one-account) · [Routing](#4-how-the-router-chooses-a-model) · [Original model](#6-model-a--original-ensemble) · [Experiment 32](#7-model-b--experiment-32) · [Review](#8-what-happens-after-scoring) · [Results](#10-how-to-read-the-results) · [Running the pipeline](#11-how-to-run-and-check-the-pipeline)

## 1. The complete flow

In everyday terms, the system reads a statement, decides how to score the batch, ranks the accounts and gives the analyst evidence to check. A report is optional.

```mermaid
flowchart TD
    A[Upload statement CSV] --> B[Check fields and sort by time]
    B --> D[Set aside optional labels by owner]
    D --> C{Trusted model available?}
    C -->|No| F[Stop and request a trusted model]
    C -->|Yes| G[Load frozen model]
    G --> H[Build account histories and payment graph]
    H --> H1[Extract features and compute the source score]
    H1 --> I{Automatic router active?}
    I -->|No| J[Use source classifier]
    I -->|Yes| K{At least 30 statement owners?}
    K -->|No| J
    K -->|Yes| L{All four batch measures in range?}
    L -->|Yes| M[Experiment 32 with fixed cutoff]
    L -->|No| N[Original ensemble with bounded Otsu cutoff]
    J --> O[Score each owner and compare with cutoff]
    M --> O
    N --> O
    O --> V{Labels available?}
    V -->|Yes| W[Compare final decisions with labels by owner]
    W --> P[Rank accounts and select payment paths]
    V -->|No| P
    P --> Q[Analyst checks transactions and context]
    Q --> R{Draft report needed?}
    R -->|Yes and path available| S[Retrieve references and generate SAR draft]
    S --> T[Analyst verifies and edits draft]
    R -->|No| U[Record review status]
    T --> U
```

**Three decisions happen at different levels.** The router selects one model for a whole file. That model scores each account separately. The analyst decides what action, if any, the evidence supports.

**How to read the arrows.** Branches show which results feed which calculation. Most computations run one after another in the current Python implementation. For example, the two Model A classifiers can work independently, but the code calls them in sequence. Model B needs the transport score before it can finish the episode score.

**What runs on a normal upload?** The system computes a source score first. With automatic routing active, the chosen expert replaces that score for the final decision. The other expert is skipped. Model B reads the transaction events directly and builds its own inputs. It never receives a list of Model A’s mistakes.

## 2. Follow one account

Suppose the uploaded file contains these four rows for account A101, along with statements for many other accounts. All amounts use the same currency.

| Time | Statement owner | Other party | Direction | Amount |
|---|---|---|---|---:|
| 10:00 | A101 | P01 | In | ₹100,000 |
| 10:15 | A101 | P02 | Out | ₹40,000 |
| 10:30 | A101 | P03 | Out | ₹35,000 |
| 10:45 | A101 | P04 | Out | ₹24,000 |

```text
                              ┌── ₹40,000 ──► P02
P01 ── ₹100,000 ──► A101 ─────┼── ₹35,000 ──► P03
                              └── ₹24,000 ──► P04
```

The three outgoing payments total ₹99,000. Within 45 minutes, A101 sent out an amount equal to **99% of the receipt**. The difference is ₹1,000. That figure describes these four entries only. We do not know the opening balance or whether the same money funded those payments.

The detector can ask several questions about this pattern.

- **Timing.** Does A101 normally make three payments this quickly?
- **Amount.** Is the receipt unusually large for A101? How closely do the outgoing amounts add up to it?
- **Repetition.** Does this happen after many receipts or only once?
- **Connections.** Do other owners in the file also transact with P02, P03 or P04?

A business paying suppliers could produce the same pattern. A reviewer would look for invoices, known relationships and previous activity before drawing a conclusion. Four rows alone cannot tell us which expert a larger batch will use or what score A101 will receive. If these were the entire file, the one-owner batch would take the small-batch fallback.

## 3. What goes into the system

### 3.1 The CSV

```csv
account_id,counterparty,direction,amount,timestamp
A101,P01,in,100000,2026-01-15 10:00:00
A101,P02,out,40000,2026-01-15 10:15:00
A101,P03,out,35000,2026-01-15 10:30:00
A101,P04,out,24000,2026-01-15 10:45:00
```

| Field | Meaning | Important detail |
|---|---|---|
| `account_id` | Owner of the statement entry | Treated as text so leading zeroes survive |
| `counterparty` | Person or account on the other side | May appear only as an external party |
| `direction` | Movement relative to the owner | `in` or `credit` means the owner received money. `out` or `debit` means the owner sent it |
| `amount` | Size of the payment | Use finite, nonnegative numbers without currency symbols or thousands separators |
| `timestamp` | When the payment occurred | Use consistent dates, times and time zones |
| `label` | Optional known classification for training or evaluation | Use `1` or `mule` for positives and `0` or `normal` for negatives. Keep it consistent for each owner |

The parser selects fields by header in any order, ignoring unrelated columns. It also accepts `sender` for the owner and `receiver`, `receiever` or `counterparty_id` for the other party. These are column aliases. Direction still determines the actual sender. If a source file always uses “sender” to mean the payer, convert it to statement-owner format first.

Use a common currency or convert amounts before upload. The five input fields have no currency conversion information. Missing required fields, ambiguous aliases, invalid values or conflicting labels can stop processing.

### 3.2 From statement rows to payments

The system sorts entries by time and creates two views.

1. **Owner history.** Each owner gets a chronological list of their own entries. This is the basis for behavioural analysis.
2. **Payment graph.** Each payment becomes an arrow from payer to recipient. If A shows ₹500 going to B and B shows the matching ₹500 arriving from A at the same time, the graph pairs those entries and counts one transfer. Two identical entries on the same side remain separate.

Only accounts with their own statement entries receive scores. A counterparty seen only at the other end of an arrow remains external. Missing history is a reason to be cautious about interpreting a path.

### 3.3 Training and prediction are different operations

**Training** uses known labels to learn patterns. **Prediction** applies previously learned patterns to a new file. A frozen model keeps its learned parameters unchanged during prediction.

| How the pipeline starts | What happens |
|---|---|
| Ordinary upload or CLI run with or without labels | Load the installed `results/routed.joblib` and score the transactions with frozen models |
| Explicit model via `--model` or `MULE_MODEL` | Use that trusted bundle. Older bundles and the legacy override use the source classifier |
| No usable model for prediction | Stop and request a model, even if labels are present |
| Labelled CSV with `--train` | Split owners roughly 70% for training and 30% for evaluation, keeping similar class proportions |

**How upload accuracy works.** The reader saves one label per owner separately in memory. The detector receives only transaction data. After routing, scoring and applying the cutoff, the pipeline matches each final decision (`bglr_pred`) to its label by account ID. Accuracy equals correct decisions divided by the number of owners. If 98 of 100 owners are classified correctly, accuracy is 98%, regardless of how many entries each owner has. Removing the label column leaves predictions unchanged and skips evaluation.

The dashboard shows results for the entire upload. These measure performance on unseen accounts only if the uploaded accounts were kept out of model development.

Standard training needs at least five labelled owners in each class. It compares behaviour, behaviour plus flow, and behaviour plus flow plus graph models using training folds. It favours the best F2 score, which gives extra importance to catching positives. The held-out accounts measure performance after selection. Standard training does not automatically build both routed experts.

## 4. How the router chooses a model

The router uses a rule based on four numbers. It does not inspect the file name, account labels or an account’s eventual score. It makes one choice for the complete batch.

| Measure | How to calculate it | What it tells us |
|---|---|---|
| Overall partner coverage | Distinct counterparties in the entire batch divided by the number of owners | How large the partner network is relative to the owner population |
| Typical partner count | Count unique partners per owner, then take the median | How many different parties a typical owner deals with |
| Typical activity | Count entries per owner, then take the median | How much history is usually available |
| Internal payment share | Fraction of statement rows whose counterparty is also a statement owner | How much of the network is visible from both sides |

The median is the middle value after sorting. For example, if three owners have 4, 7 and 90 partners, the median is 7. One extremely busy account has limited influence on that measure.

The builder records the minimum and maximum of each measure across Experiment 32 training populations. It allows extra room on each side of those ranges. The allowances are 0.2 for coverage, 3 partners, 20 entries and 0.002 for internal share, equivalent to 0.2 percentage points.

| Decision in order | Route | How the cutoff is chosen |
|---|---|---|
| Fewer than 30 owners | Saved source classifier | Its stored cutoff |
| At least 30 owners and all four measures fall inside the allowed ranges | Experiment 32 | Fixed cutoff of about 0.233453 |
| At least 30 owners and any measure falls outside | Original ensemble | Otsu uses the batch’s scores within bounds of 0.485 to 0.655 |

For example, take a batch of 1,000 owners and 1,120 distinct counterparties. Suppose the median owner has nine partners and 47 entries, and 0.1% of entries involve another owner. The four numbers are 1.12, 9, 47 and 0.001. They fit the reference bundle’s approximate ranges of 0.812–1.276, 6–15, 4–84 and 0–0.2%. This batch goes to Model B. Changing the internal share alone to 1.3% sends it to Model A.

The ranges are a heuristic. A batch can resemble the training population on these four measures and still behave differently. The router does not know which model would be most accurate on a new unlabeled file. Splitting one file into smaller uploads may change the route, the available network context and the cutoff.

## 5. What the detector learns from transactions

A **feature** is a number that summarises something about an account. For example, “three recipients in 45 minutes” can become a recipient count and a time interval. The two experts use different combinations of these measurements.

```mermaid
flowchart TD
    CSV[Ordered transactions] --> H[Owner histories]
    CSV --> G[Directed payment graph]
    H --> M[Daily and weekly Markov states]
    M --> B[42 basic behaviour values]
    M --> E[Extra timing, duration and entropy measures]
    G --> F[FIFO matching and BFS depth]
    F --> V[8 flow values]
    G --> N[Graph encoder]
    B --> N
    N --> Z[8 owner and 8 neighbour values]
    B --> T[Source classifier inputs]
    E --> T
    V --> T
    Z --> T
    T --> P[Source score and saved cutoff]
```

The source classifier uses the feature set chosen during training. The standard choices are behaviour alone, behaviour plus flow, or all three groups. Logistic regression assigns a learned weight to each input and converts their weighted sum into a score. These calculations also supply the original expert with features and the dashboard with review data.

### Behaviour over time

The original model groups transactions by day and by week. It gives each period a state.

| State | Meaning |
|---|---|
| S1 | Active with no high-activity condition met |
| S2 | High incoming value |
| S3 | High outgoing value |
| S4 | High transaction count |
| S5 | No entries during the period |

The standard model learns high-activity limits from training data. When several conditions apply, incoming value takes priority, followed by outgoing value and then count. This matters when money comes in and goes out on the same day. Transaction-level features retain information that one daily state can miss.

A **Markov chain** counts how often one state follows another. If high inflow is followed by high outflow on eight of ten occasions, the observed rate is 80% before smoothing. The implementation adds a small allowance for rare transitions, so short histories do not produce overly certain estimates.

It also estimates the long-run share of time in each state, how predictable the sequence is, how long states last and how often activity follows an idle period. These are inputs to a classifier. No single sequence automatically causes an alert.

| Calculation | What goes in | What comes out and why it matters |
|---|---|---|
| Transition matrix | Two consecutive states at a time | A five-by-five table of likely next states, separately for days and weeks |
| Steady state | Each transition matrix | Five long-run proportions that describe where the account tends to spend time |
| Entropy | The possible transitions and their frequencies | A measure of how varied the next step tends to be |
| Semi-Markov duration | Consecutive periods in the same state | Typical time spent in a state relative to the training population |
| Cycles and idle periods | The ordered states | Counts of recurring patterns and the longest stretch of inactivity |
| Transaction order | Individual entries and their timestamps | Measures of direction changes, timing and forwarding that daily totals can hide |

### Movement of money

The common flow calculation produces **eight numbers per owner**. Fan-in counts senders, fan-out counts recipients, and reciprocity measures how many partners appear on both sides. Balance compares the smaller of total inflow and outflow with the larger. The other four numbers are the share of receipts paired with later payments, the median delay, average amount similarity and maximum path depth.

**First in, first out (FIFO)** pairs the oldest eligible receipt with the next payment within 48 hours. Each pair uses one receipt and one payment. For A101, the opening ₹100,000 receipt pairs with ₹40,000 after 15 minutes. Their similarity is 40,000 ÷ 100,000 = 0.40. The separate burst detector can consider all three payments together.

Experiment 32 adds several ways to examine flows.

| Method | Plain-language question |
|---|---|
| Amount allocation | How much of a receipt could later payments account for without spending the same debit twice? |
| Optimal transport | When several receipts and payments overlap, how could their amounts be matched while allowing unmatched money? |
| Retention analysis | How long until most of a receipt appears to leave? What if the statement ends first? |
| Relative amounts | Is this amount unusually large compared with this owner’s typical payments? |
| Burst detection | Could a group of smaller payments together account for one large receipt? |

For A101, comparing ₹100,000 with only the first ₹40,000 payment overlooks the ₹35,000 and ₹24,000 payments. The burst detector checks groups of up to four among the next six outgoing payments within 72 hours. It weighs how closely the amounts match and how unusual the activity is for that owner. Candidate matches are estimates.

### Connections between accounts

A **graph** is a map of accounts connected by payments. The models can use an account’s own activity and information about its neighbours. Experiment 32 also uses weekly snapshots to learn how its connections evolve. Accounts sharing a counterparty may simply use the same legitimate service.

The shared **graph encoder** starts with 42 behavioural values for each owner. It marks external parties as having no observed statement history. Each node receives numerical messages from incoming and outgoing neighbours, using payment value and age. During training, the encoder learns to produce consistent descriptions even when some inputs are temporarily hidden. During prediction, its saved weights produce eight numbers per node. Averaging the immediate neighbours’ descriptions supplies another eight values per owner. This lets Model A compare the owner’s behaviour with the surrounding network.

Breadth-first search, or **BFS**, explores nearby payments first and then follows more distant ones. It has two jobs. Before classification, the original flow model can use the maximum path depth as one input. After classification, the review process selects example paths for analysts. Finding another flagged account is never required to keep a flag.

## 6. Model A — original ensemble

An **ensemble** combines predictions from multiple models. This expert uses two.

```mermaid
flowchart TD
    A[Ordered owner history] --> H[24 history features]
    H --> K[Standardise and clip extreme values]
    K --> N[Five nearest neighbours]
    H -->|22 features| F[96 ExtraTrees]
    C[Behaviour, flow and graph features] --> F
    F -->|80 percent| S[Weighted score per owner]
    N -->|20 percent| S
    S --> T[Otsu split across the batch]
    T --> B[Limit cutoff to 0.485 through 0.655]
    S --> V{Score at or above cutoff?}
    B --> V
    V -->|Yes| R[Flag for review]
    V -->|No| U[Below cutoff]
```

**Why these two classifiers?** Trees can learn combinations of conditions. Nearest neighbours ask whether the account resembles known examples. In the six development transfers, the 80/20 combination achieved the highest mean accuracy in the original search. The installed reference bundle uses D2 as its training source. The six-transfer benchmark used three different sources in turn.

Both branches draw on a 24-number history summary. It covers partner concentration, new and recurring partners, amount distribution, timing and changes of direction. Two of those numbers compare how common pairs and triples of events are among mule and legitimate training accounts. A positive log likelihood ratio favours the mule pattern. The nearest-neighbour branch uses all 24 numbers. The tree branch excludes these two ratios.

1. **ExtraTrees, 80%.** A forest of 96 decision trees examines combinations of behavioural, financial, network and account-history features. The forest averages its trees’ scores.
2. **Five nearest neighbours, 20%.** The system looks for five training accounts with similar transaction histories. It puts the history measures on comparable scales and limits extreme values before measuring distance. Each neighbour gets one vote.

Suppose the forest gives A101 a score of 0.90 and four of the five neighbours were labelled positive. The neighbour score is 4 ÷ 5 = 0.80.

```text
Final score = 0.80 × 0.90 + 0.20 × 0.80
            = 0.72 + 0.16
            = 0.88
```

**Otsu’s method** sorts scores for the batch and looks for a dividing point that separates a lower-scoring group from a higher-scoring group. It uses the scores alone. If the example cutoff were 0.65, A101 would be flagged. If the scores have too little variation to support a split, the original ensemble uses 0.5.

The current implementation limits the cutoff to **0.485–0.655**. A raw cutoff of 0.20 becomes 0.485, 0.55 stays 0.55, and 0.90 becomes 0.655. This limits extreme decisions when most scores cluster near one end. The bounds apply to the cutoff only. A101 keeps its score of 0.88. See the [original decision replay](detection/otsu_original_replay.csv).

The trees and neighbours remain frozen even though the cutoff can vary. A score of 0.88 does not establish an 88% probability of criminal activity.

## 7. Model B — Experiment 32

This expert combines several ways of examining the same statement. **Stacking** means a second model learns how to combine the earlier models’ scores. Here, logistic regression learns those combinations from labelled accounts that were kept separate from base-model training.

```mermaid
flowchart TD
    E[Ordered transaction events] --> S[6 sequence scores]
    E --> F[6 financial scores]
    E --> G[5 graph scores]
    E --> R[6 scores from different training strategies]
    E --> D[1 dedicated burst score]
    S --> B[Broad stack of 23 scores]
    F --> B
    G --> B
    R --> B
    F -->|Combined financial score| C[Compact stack]
    G -->|Weekly network score| C
    R -->|Curriculum score| C
    D --> C
    B --> U[Burst stack]
    D --> U
    F -->|Combined financial score| U
    G -->|Timed motif score| U
    C -->|75 percent| V[Final score]
    U -->|25 percent| V
    V --> T{At or above the fixed cutoff?}
    T -->|Yes| Y[Flag for review]
    T -->|No| N[Below cutoff]
```

### Where the 24 scores come from

Model B was developed because the original ensemble missed many mules in simulated populations with overlapping legitimate and suspicious behaviour. For instance, a merchant may regularly pay several suppliers after receiving customer payments. A mule may forward funds only occasionally. Looking at both short incidents and longer histories helps the model distinguish these cases.

The following tables follow the scoring code. **Each row produces one score per owner.** Several rows use the same underlying information. Their scores can be correlated, so simply counting how many models flag an account would give some evidence too much influence.

#### Group 1 — six ways to read the transaction sequence

The input is the most recent 64 entries, or all entries for a shorter history. The sequence includes direction, amount relative to the owner’s median, time gaps and position. The first three models use transaction-level states derived from direction and relative size. These differ from the five daily and weekly states in section 5.

| Algorithm | What it does | What its score captures |
|---|---|---|
| Hidden Markov model (HMM) | Fits one sequence model per class and compares how well each explains the observed events | Whether the sequence looks more like known mule or legitimate histories |
| Second-order Markov model | Counts which state follows each pair of earlier states. A tree classifier reads these frequencies | Longer recurring patterns that a single transition misses |
| Continuous-time Markov model | Divides observed changes by time spent in each state and passes these rates to trees | Whether similar sequences happen minutes or days apart |
| Change-point detection | Scans possible breaks in a history, then scores the largest shifts using trees | Sudden changes in transaction size, timing or direction |
| Temporal convolutional network (TCN) | Slides learned filters across nearby and spaced-out entries | Local patterns such as a receipt followed by several debits |
| Transformer | Uses attention to connect transactions across the sequence | Relationships that can persist through intervening ordinary activity |

#### Group 2 — six ways to examine money movement

These classifiers share history, relay and network measurements. Each specialised forest adds one view of the flow. The combined forest uses them together.

| Algorithm | What it does | What its score captures |
|---|---|---|
| Amount-conserving matching | Allocates available debit amounts to earlier receipts without double-counting | How much incoming value could have moved onward |
| Optimal transport | Weighs several possible receipt-to-payment allocations and permits unmatched value | Redistribution when multiple receipts and debits overlap |
| Multiple-instance learning (MIL) | Learns from up to eight candidate episodes using the owner’s label | Whether a short unusual episode deserves attention within an ordinary history |
| Survival analysis | Estimates the share of receipts still short of 85% redistribution at 12, 36 and 72 hours, accounting for statements that end early | How quickly most funds appear to leave |
| Relative financial analysis | Compares activity with the owner’s typical payment size and total flows | Whether a payment is unusually large for this owner |
| Combined financial forest | Reads all four financial feature groups together with the shared inputs | Whether several financial signals reinforce each other |

**One dependency matters here.** MIL first scores individual episodes. When episodes exist, the account score is 75% of the transport classifier’s score plus 25% of the strongest episode score. Without an observed episode it keeps the transport score. The combined financial forest uses measurements directly and does not average these six scores.

#### Group 3 — five ways to read the payment network

The graph models use statement owners, counterparties, payment direction, amount and timing. Their inputs come from the upload. External parties can help describe a neighbourhood without receiving an account verdict.

| Algorithm | What it does | What its score captures |
|---|---|---|
| GraphSAGE | Averages information from nearby parties | The owner’s relationship to its local network |
| Graph attention network (GAT) | Learns how much weight to give each neighbour | Whether particular connections carry stronger evidence |
| Temporal graph network | Updates an owner’s memory every active week through a gated recurrent unit (GRU) | How connections and payment activity evolve |
| Heterogeneous graph model | Uses separate transformations for owners, partners and payment directions | How the owner’s sending and receiving roles differ |
| Temporal motif classifier | Counts short timed patterns, then scores them with trees | Rapid forwarding, splits and payments back to a previous party |

#### Group 4 — six ways to learn from difficult examples

These models consume the account feature table. Each learned its own decision rule during offline training. On upload, the saved models calculate six scores without changing their weights.

| Training algorithm | How it learned | Why include it |
|---|---|---|
| Group distributionally robust optimisation (Group DRO) | Increased the influence of populations with larger errors | Give difficult populations a stronger voice |
| Domain-adversarial learning | Trained the representation to retain class information while making population identity harder to infer | Reduce dependence on where the training data came from |
| Supervised contrastive learning | Brought representations of same-class examples closer together | Help separate accounts with similar surface behaviour |
| Curriculum learning | Grew a forest with 24, 48 and finally 96 trees, progressively adding harder examples | Learn clear cases first, then ambiguous ones |
| Iterative hard-example mining | Repeatedly increased the training weight of owners that previous trees misclassified | Learn from both missed mules and false alarms |
| Multi-generator training | Added six populations from a second synthetic generator to one forest’s training data | Expose that classifier to other transaction patterns |

#### Group 5 — one dedicated burst score

For each receipt, the detector tests subsets of up to four of the next six debits within 72 hours. It compares the candidate split with the owner’s usual payment sizes and activity rate. It summarises strong matches and repeated episodes, then a tree classifier turns those measurements into one score.

Return to A101. Even if two routine payments of ₹500 and ₹1,000 were interspersed with the three larger debits, the detector could still examine the subset ₹40,000 + ₹35,000 + ₹24,000. That is why it tests combinations. The resulting score is separate from the six financial scores.

### How 24 scores become one decision

Each stack uses standardised logistic regression. It puts the input scores on comparable scales, learns a weight for each and converts the weighted sum into one number between zero and one. A small regularisation penalty helps limit overly large weights. This lets the combination learn how much to rely on overlapping evidence.

| Stack | Exact inputs | Output and destination |
|---|---|---|
| Broad | 6 sequence + 6 financial + 5 graph + 6 generalisation scores | One score passed to the burst stack |
| Burst | Dedicated burst, combined financial, timed motif and broad scores | One score with 25% of the final weight |
| Compact | Dedicated burst, combined financial, curriculum and weekly graph scores | One score with 75% of the final weight |

The code evaluates broad, burst and compact in that order. The compact calculation could run independently of the other two. The dedicated burst score enters both final stacks directly. It is excluded from the broad stack.

To reduce overfitting, the broader model produces its intermediate training scores using four groups of populations. Each group receives scores from a model that learned from the other groups.

### How the final score becomes an alert

The primary training set contains 18 synthetic populations of 250 owners each, or 4,500 owners. The generator varies the mule share (2%, 10% or 20%), the history length (60 or 120 days) and the random seed. One classifier also gets the six auxiliary populations described above. A separate 12 populations train the combinations. Another 12 help set cutoffs.

The 75/25 blend achieved the highest development accuracy among the configurations that reached the selection targets of 85% accuracy, 60% mean recall and 75% balanced accuracy. Those targets guided selection. They are not guarantees for a new file.

```text
Final score = 0.75 × compact score + 0.25 × burst score
Cutoff      = 0.23345296006138277
Decision    = flag when the final score is at least the cutoff
```

For example, suppose A101’s broad score is 0.79. It enters the burst stack alongside the dedicated burst, financial and motif scores. Suppose the burst stack returns 0.20 and the compact stack returns 0.28. The final calculation gives 0.75 × 0.28 + 0.25 × 0.20 = **0.26**. This would trigger review. Each expert has its own score scale. Comparing this 0.26 directly with Model A’s 0.88 would be misleading.

## 8. What happens after scoring

```mermaid
flowchart TD
    A[Final account verdicts] --> R[Rank owners by score]
    G[Payment graph] --> B[Trace upstream and downstream with BFS]
    B --> P[Select and deduplicate example paths]
    A --> P
    P --> C[Average node embeddings per path]
    C --> H[Group similar paths with HDBSCAN when possible]
    R --> Q[Analyst review queue]
    H --> Q
    Q --> D{Draft requested and path available?}
    D -->|No| X[Record review status]
    D -->|Yes| S[Replace identifiers with aliases]
    PDF[Local PDF reference text] --> V[Embed text and search with FAISS]
    V --> L[LangChain prepares the prompt]
    S --> L
    L --> M[Groq generates a SAR draft]
    M --> Y[Analyst checks facts and references]
    Y --> X
```

### Rank accounts and trace payments

The highest scores appear first in the review queue. The system searches upstream for possible sources and downstream for possible destinations. It searches each direction separately, using up to three transfers in a 48-hour window and examining at most 256 edges per direction per starting owner.

For each owner, it prefers a longer example path, breaking ties in favour of a more recent ending. It removes repeated copies of the same path. If there are at least five paths, a clustering algorithm called HDBSCAN groups similar path representations. Clusters help describe the network and do not change the verdict.

For clustering, the system averages the node embeddings along each chosen path. HDBSCAN looks for dense groups of similar path descriptions without requiring a predetermined number of groups. The minimum cluster size is five. A cluster ID of −1 means unassigned. When fewer than five paths exist, all remain unassigned. Grouping never feeds back into the account cutoff.

A path like `P01 → A101 → P02` shows two observed transfers. Its total edge value could be ₹140,000 because the two payments were ₹100,000 and ₹40,000. That total does not mean ₹140,000 of unique funds passed through A101. The example paths are also not an exhaustive list of every branch.

### Review the underlying evidence

For the A101 example, a reviewer should inspect all four rows, check whether similar patterns recur, look at counterparties and ask what business activity might explain the transfers. An account can be flagged without appearing on a selected path. A below-cutoff account can still require investigation.

The workspace shows the selected model, routing reason when available, cutoff, account scores and example paths. Review status is stored in the browser tab. A change of review status does not retrain the detector.

### Prepare an optional Suspicious Activity Report

For a subject with a review path, the analyst can request a **Suspicious Activity Report (SAR)** draft.

1. The backend finds paths involving the subject.
2. The report pipeline splits local PDF text into passages. The MiniLM embedding model converts the passages into numerical descriptions. FAISS searches for excerpts similar to the report query. Supplying retrieved text to the writer is called retrieval-augmented generation (RAG).
3. It replaces account identifiers with aliases such as “Subject” and “Party 1”.
4. LangChain sends the prepared path information, amounts and reference excerpts to the configured Groq cloud model.
5. The analyst checks the draft against the statement and original references before deciding whether to export it.

The optional writing step sends information outside the local system. Aliasing identifiers still leaves transaction details in the prompt. Only use approved information. The report writer has no role in the classification decision, and DETECTRA does not file reports.

## 9. Where to find the evidence

Paths below are relative to the run’s output directory.

| File | What to look for |
|---|---|
| `results/metrics.json` | Training or prediction mode, selected model, routing reason and cutoff when routed |
| `results/account_verdicts.csv` | One row per owner, risk score, final flag, review rank and path coverage |
| `markov_steady_states.csv` | Behavioural summaries and the earlier Markov prediction |
| `bfs_transaction_paths.csv` | Individual payment steps in selected paths |
| `bfs_chain_summary.csv` | Path totals, timing, accounts and flag counts |
| `results/chain_clusters.csv` | Descriptive groupings of similar paths |
| `results/confirmed_mule_chains.csv` | Path summaries joined to cluster information. Inspect the flag columns before interpreting a row |
| `results/population.json` | Optional batch summary when profiling is enabled |

**Important legacy field names**

- `markov_pred` is an earlier behavioural decision. It can disagree with the final decision.
- `bglr_pred` is the final account flag used by the application, including when an ensemble produced it.
- `risk_score` and `threshold` belong to the selected model. `review_rank` orders accounts by score.
- `in_bfs_chain` means the account appears in a selected example path.
- `confirmed_mule_chain` means at least one scored owner on the path was flagged. It does not record independent confirmation of wrongdoing.

The routed experts omit the older classifier’s feature contributions because those values would explain a different model. The reviewer can still inspect transaction evidence. The application does not provide a complete account-specific explanation of every ensemble score.

## 10. How to read the results

All figures below come from **synthetic data**. The experts were tested on different populations. The percentages do not tell us which model would be better on an unfamiliar bank’s records.

| Evaluation | Mean accuracy | Mean recall | False alarms | Missed mules |
|---|---:|---:|---:|---:|
| Original ensemble, six development transfers | 97.40% | 97.28% | 44 | 62 |
| Original ensemble, reserved owners from those transfers | 97.70% | 97.34% | 15 | 26 |
| Experiment 32, final 60 new populations | 85.31% | 63.07% | 1,594 | 609 |

For the original ensemble, a transfer means learning from one source dataset and evaluating on a different target dataset. Three source files produce six ordered pairs. Each target owner can appear twice. Reserved labels were excluded from selection in that search, but the model could use the full batch’s unlabelled network and score distribution.

### What happened to the 15,000 accounts in the final test?

| Known synthetic label | Flagged | Below cutoff | Total |
|---|---:|---:|---:|
| Mule | 991 | 609 | 1,600 |
| Legitimate | 1,594 | 11,806 | 13,400 |
| **Total** | **2,585** | **12,415** | **15,000** |

- **Accuracy** asks how often the decision was correct. Here, 12,797 of 15,000 decisions were correct, or 85.31%.
- **Recall** asks how many actual mules were found. Across all accounts, 991 of 1,600 were found, or 61.94%. Computing recall separately for each population and averaging those 60 percentages gives 63.07%. The figures differ because the populations contain different numbers of mules.
- **Precision** asks how many flags were correct. Of 2,585 flags, 991 matched a mule label, or 38.34%.
- **Balanced accuracy** gives equal weight to catching mules and correctly clearing legitimate accounts. The mean was 75.59%.

Why track several measures? Clearing every account would score 89.33% accuracy on this test and miss all 1,600 mules. The review workload and missed cases matter as much as the headline accuracy.

The final challenger raised two more false alarms and missed one more mule on these same accounts. Experiment 32 stayed frozen. This test used new samples from the same simulator. It does not validate real-world performance, and the router has not been shown to choose the best model on arbitrary populations.

## 11. How to run and check the pipeline

Run commands from the repository root after following the [installation guide](README.md#quick-start). Load only trusted model bundles.

**Build the routed bundle once** if it is missing. This example needs the local labelled D2 file. The builder refuses to overwrite an existing bundle.

```bash
python -m detection.routing \
  --source uploads/synthetic_mule_transactions_d2.csv \
  --output results/routed.joblib
```

**Score a statement using the frozen experts.** Replace `statement.csv` with your file. The model path is optional when the bundle is installed at the default location.

```bash
python run_pipeline_all.py \
  --input statement.csv \
  --model results/routed.joblib \
  --profile \
  --output demo/routed
```

**Check the result.** Open `demo/routed/results/metrics.json`. Confirm that `mode` is `predict`, inspect `selected` and read `evaluation.routing`. For labelled files, read `evaluation.<selected>.uploaded.accuracy`, where `<selected>` is the selected model name. Then open `account_verdicts.csv` in the same folder and follow a flagged owner into the path files.

For the API, set `MULE_MODEL` to the trusted bundle path before starting the backend to override the default model location. The optional `--routing legacy` flag or `MULE_ROUTING=legacy` setting uses the saved source classifier instead.

## 12. Where to inspect the implementation

| Question | Source |
|---|---|
| How does a run start? | [Pipeline entry point](run_pipeline_all.py) and [backend](backend/server.py) |
| How are inputs validated and routed? | [CSV parser](detection/evaluation.py), [router](detection/routing.py) and [decision logic](detection/fusion.py) |
| How does the original model describe behaviour? | [Markov features](detection/behaviour.py), [history features](detection/search_features.py) and [graph encoder](detection/encoder.py) |
| How does Experiment 32 score a batch? | [Frozen specialist](detection/specialist.py), [burst detector](detection/deep_burst.py), [financial evidence](detection/deep_data.py) and [stacking](detection/deep_study.py) |
| How are review paths and drafts produced? | [Temporal graph](detection/temporal.py), [review tables](detection/output.py) and [SAR generator](SAR/ragv3.py) |
| Where can I check the measurements? | [Original development](detection/accuracy_results_ranking.csv), [reserved results](detection/accuracy_validation.csv), [final test](detection/final_results.csv) and [frozen method record](detection/FINAL_METHOD.md) |
