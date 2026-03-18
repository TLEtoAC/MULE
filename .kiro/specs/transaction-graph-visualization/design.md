# Design Document: Transaction Graph Visualization

## Overview

This feature extends the Detectra web UI with an interactive 3D transaction graph visualization system. The system enables fraud analysts to upload transaction CSV files, monitor real-time processing through the existing backend pipeline (MARKOV → BFS → BGLR2), and explore transaction networks through an immersive 3D graph interface.

The design integrates seamlessly with the existing Detectra UI aesthetic (dark theme, cyan accents, glassmorphic elements) and leverages the current tech stack (React, Three.js via @react-three/fiber, Framer Motion). The backend pipeline remains completely unmodified—this feature acts as a visualization layer on top of existing outputs.

### Key Design Principles

1. **Non-invasive Integration**: Zero modifications to backend pipeline code
2. **Performance-First**: Handle graphs with 5000+ edges at 30+ FPS
3. **Progressive Enhancement**: Graceful degradation for large datasets
4. **Consistent UX**: Match existing Detectra design language
5. **Analyst-Centric**: Optimize for fraud investigation workflows

## Architecture

### High-Level Component Structure

```
App.jsx
├── Navbar (existing)
├── Hero (existing)
├── SystemOverview (existing)
└── TransactionAnalysis (new)
    ├── UploadPage
    │   ├── CSVUploader
    │   └── FileValidator
    ├── ProcessingMonitor
    │   ├── PipelineStageIndicator
    │   └── ProgressBar
    └── GraphVisualization
        ├── GraphCanvas (Three.js scene)
        ├── ForceDirectedLayout
        ├── NodeRenderer
        ├── EdgeRenderer
        ├── InteractionController
        ├── TooltipOverlay
        ├── DetailPanel
        └── FilterControls
```

### Data Flow Architecture

```mermaid
graph TD
    A[User Uploads CSV] --> B[FileValidator]
    B --> C{Valid?}
    C -->|No| D[Error Display]
    C -->|Yes| E[Backend Pipeline Trigger]
    E --> F[MARKOV Stage]
    F --> G[BFS Stage]
    G --> H[BGLR2 Stage]
    H --> I[Output Files Generated]
    I --> J[CSVParser]
    J --> K[GraphDataBuilder]
    K --> L[ForceDirectedLayout]
    L --> M[GraphCanvas Render]
    M --> N[User Interaction]
    N --> O{Interaction Type}
    O -->|Hover| P[Tooltip Display]
    O -->|Click| Q[Detail Panel]
    O -->|Filter| R[Graph Update]
```

### Technology Stack Integration

- **React 19.2.0**: Component architecture and state management
- **Three.js 0.182.0**: 3D rendering engine
- **@react-three/fiber 9.5.0**: React renderer for Three.js
- **@react-three/drei 10.7.7**: Three.js helpers (OrbitControls, Html)
- **Framer Motion 12.29.0**: Animation and transitions
- **Lucide React 0.563.0**: Icon system
- **Vite 7.2.4**: Build tool and dev server

## Components and Interfaces

### 1. TransactionAnalysis Component

**Purpose**: Root component for the new feature, manages routing between upload, processing, and visualization states.

**State Management**:
```javascript
{
  currentView: 'upload' | 'processing' | 'visualization',
  uploadedFile: File | null,
  processingStatus: PipelineStatus,
  graphData: GraphData | null,
  error: string | null
}
```

**Interface**:
```typescript
interface TransactionAnalysisProps {
  // No props - top-level feature component
}

interface TransactionAnalysisState {
  currentView: ViewState;
  uploadedFile: File | null;
  processingStatus: PipelineStatus;
  graphData: GraphData | null;
  error: string | null;
}

type ViewState = 'upload' | 'processing' | 'visualization';
```

### 2. CSVUploader Component

**Purpose**: Handles file selection, validation, and upload initiation.

**Interface**:
```typescript
interface CSVUploaderProps {
  onFileUpload: (file: File) => Promise<void>;
  isProcessing: boolean;
}

interface FileValidationResult {
  valid: boolean;
  errors: string[];
  warnings: string[];
}
```

**Validation Rules**:
- File extension must be `.csv`
- File size limit: 50MB
- Required columns: `sender`, `receiver`, `amount`, `timestamp`
- Column validation performed on first 10 rows for performance

### 3. ProcessingMonitor Component

**Purpose**: Displays real-time pipeline execution status.

**Interface**:
```typescript
interface ProcessingMonitorProps {
  status: PipelineStatus;
  onComplete: (outputs: PipelineOutputs) => void;
  onError: (error: Error) => void;
}

interface PipelineStatus {
  currentStage: 'markov' | 'bfs' | 'bglr' | 'complete' | 'error';
  stages: {
    markov: StageStatus;
    bfs: StageStatus;
    bglr: StageStatus;
  };
  startTime: number;
  estimatedCompletion: number | null;
}

interface StageStatus {
  status: 'pending' | 'running' | 'complete' | 'error';
  progress: number; // 0-100
  message: string;
  startTime: number | null;
  endTime: number | null;
}

interface PipelineOutputs {
  markovSteadyStates: string; // CSV content
  bfsTransactionPaths: string;
  bfsChainSummary: string;
  chainClusters: string;
  confirmedMuleChains: string;
}
```

**Status Polling Strategy**:
- Poll backend API every 2 seconds during processing
- Exponential backoff on errors (2s, 4s, 8s, max 30s)
- WebSocket connection for real-time updates (future enhancement)

### 4. GraphCanvas Component

**Purpose**: Three.js scene container and renderer.

**Interface**:
```typescript
interface GraphCanvasProps {
  graphData: GraphData;
  selectedNode: string | null;
  hoveredElement: HoveredElement | null;
  filterMode: FilterMode;
  onNodeClick: (nodeId: string) => void;
  onNodeHover: (nodeId: string | null) => void;
  onEdgeHover: (edge: Edge | null) => void;
}

interface GraphData {
  nodes: Node[];
  edges: Edge[];
  metadata: GraphMetadata;
}

interface Node {
  id: string;
  label: string;
  position: Vector3;
  size: number;
  color: string;
  anomalyScore: number;
  transactionCount: number;
  inflowOutflowRatio: number;
  totalInflow: number;
  totalOutflow: number;
  isMule: boolean;
}

interface Edge {
  id: string;
  source: string;
  target: string;
  weight: number; // transaction amount
  timestamp: number;
  isSuspicious: boolean;
  color: string;
}

interface GraphMetadata {
  totalNodes: number;
  totalEdges: number;
  suspiciousEdges: number;
  dateRange: [number, number];
  maxTransactionAmount: number;
}

type FilterMode = 'all' | 'suspicious-only';

interface HoveredElement {
  type: 'node' | 'edge';
  data: Node | Edge;
  screenPosition: [number, number];
}
```

### 5. ForceDirectedLayout Component

**Purpose**: Computes node positions using force-directed graph algorithm.

**Algorithm**: D3-force inspired implementation
- **Repulsion Force**: Nodes repel each other (prevents overlap)
- **Attraction Force**: Connected nodes attract (shows relationships)
- **Center Force**: Pulls graph toward center (prevents drift)
- **Collision Force**: Prevents node overlap based on size

**Interface**:
```typescript
interface ForceDirectedLayoutProps {
  nodes: Node[];
  edges: Edge[];
  iterations: number; // default: 300
  onLayoutComplete: (positions: Map<string, Vector3>) => void;
}

interface ForceConfig {
  repulsionStrength: number; // default: -300
  attractionStrength: number; // default: 0.1
  centerStrength: number; // default: 0.05
  damping: number; // default: 0.9
  minDistance: number; // default: 30
}
```

**Performance Optimization**:
- Use Web Workers for layout computation (offload from main thread)
- Barnes-Hut approximation for O(n log n) complexity
- Adaptive iteration count based on graph size
- Incremental layout updates for filtering

### 6. NodeRenderer Component

**Purpose**: Renders graph nodes as Three.js meshes.

**Rendering Strategy**:
- **Small graphs (<1000 nodes)**: Individual SphereGeometry per node
- **Large graphs (≥1000 nodes)**: InstancedMesh for batch rendering
- **LOD (Level of Detail)**: Reduce geometry complexity when zoomed out

**Interface**:
```typescript
interface NodeRendererProps {
  nodes: Node[];
  selectedNode: string | null;
  hoveredNode: string | null;
  onNodeClick: (nodeId: string) => void;
  onNodeHover: (nodeId: string | null) => void;
}
```

**Visual Encoding**:
- **Size**: Proportional to `sqrt(transactionCount)` (range: 5-25 units)
- **Color**: 
  - Normal: `#6FFAFF` (cyan)
  - Mule: `#FF6F6F` (red)
  - Selected: `#FFFFFF` (white)
  - Hovered: Brighten by 30%
- **Glow**: Emissive material for suspicious nodes

### 7. EdgeRenderer Component

**Purpose**: Renders transaction edges as lines or curves.

**Rendering Strategy**:
- **Small graphs (<5000 edges)**: Individual Line2 (thick lines)
- **Large graphs (≥5000 edges)**: InstancedMesh with cylinder geometry
- **Curved edges**: QuadraticBezierCurve3 for better visual separation

**Interface**:
```typescript
interface EdgeRendererProps {
  edges: Edge[];
  nodePositions: Map<string, Vector3>;
  hoveredEdge: Edge | null;
  filterMode: FilterMode;
  onEdgeHover: (edge: Edge | null) => void;
}
```

**Visual Encoding**:
- **Width**: Proportional to `log(weight + 1)` (range: 0.5-3 units)
- **Color**:
  - Normal: `rgba(111, 250, 255, 0.3)` (semi-transparent cyan)
  - Suspicious: `rgba(255, 111, 111, 0.8)` (opaque red)
  - Hovered: Full opacity
- **Animation**: Particle flow along edge direction (optional, performance-gated)

### 8. InteractionController Component

**Purpose**: Manages camera controls and user interactions.

**Features**:
- **OrbitControls**: Mouse drag to rotate, wheel to zoom
- **Raycasting**: Detect mouse hover/click on nodes and edges
- **Touch Support**: Pinch-to-zoom, two-finger pan
- **Keyboard Shortcuts**:
  - `F`: Focus on selected node
  - `R`: Reset camera
  - `Space`: Toggle filter mode

**Interface**:
```typescript
interface InteractionControllerProps {
  camera: THREE.Camera;
  graphData: GraphData;
  onNodeClick: (nodeId: string) => void;
  onNodeHover: (nodeId: string | null) => void;
  onEdgeHover: (edge: Edge | null) => void;
}
```

**Zoom Limits**:
- Min distance: 50 units
- Max distance: 2000 units
- Smooth damping: 0.05

### 9. TooltipOverlay Component

**Purpose**: Displays contextual information on hover.

**Interface**:
```typescript
interface TooltipOverlayProps {
  hoveredElement: HoveredElement | null;
}

interface NodeTooltipData {
  accountId: string;
  transactionCount: number;
  inflowOutflowRatio: number;
  anomalyScore: number;
  totalInflow: number;
  totalOutflow: number;
}

interface EdgeTooltipData {
  amount: number;
  timestamp: number;
  isSuspicious: boolean;
  source: string;
  target: string;
}
```

**Positioning**:
- Follow mouse cursor with 10px offset
- Clamp to viewport bounds
- Fade in/out with 150ms transition

### 10. DetailPanel Component

**Purpose**: Shows comprehensive account information on node click.

**Interface**:
```typescript
interface DetailPanelProps {
  node: Node | null;
  transactions: Transaction[];
  onClose: () => void;
}

interface Transaction {
  id: string;
  type: 'incoming' | 'outgoing';
  counterparty: string;
  amount: number;
  timestamp: number;
  isSuspicious: boolean;
}
```

**Layout**:
- Slide-in panel from right (400px width)
- Glassmorphic background matching Detectra theme
- Scrollable transaction list
- Grouped by incoming/outgoing
- Sortable by amount, timestamp

### 11. FilterControls Component

**Purpose**: Provides UI controls for graph filtering.

**Interface**:
```typescript
interface FilterControlsProps {
  filterMode: FilterMode;
  onFilterChange: (mode: FilterMode) => void;
  visibleCounts: {
    nodes: number;
    edges: number;
    totalNodes: number;
    totalEdges: number;
  };
}
```

**UI Elements**:
- Toggle button: "All Transactions" / "Suspicious Only"
- Counter display: "Showing X of Y transactions"
- Reset button: Clear all filters

## Data Models

### CSV Parsing Models

**Input CSV Schemas**:

1. **Transaction Input** (`synthetic_mule_transactions.csv`):
```typescript
interface TransactionRow {
  sender: string;
  receiver: string;
  amount: number;
  timestamp: string; // ISO 8601 or Unix timestamp
}
```

2. **Markov Output** (`markov_steady_states.csv`):
```typescript
interface MarkovRow {
  account_id: string;
  ground_truth_label?: number;
  pi_S1: number;
  pi_S2: number;
  pi_S3: number;
  pi_S4: number;
  pi_S5: number;
  anomaly_score: number;
}
```

3. **BFS Transaction Paths** (`bfs_transaction_paths.csv`):
```typescript
interface BFSPathRow {
  chain_id: string;
  hop: number;
  source: string;
  destination: string;
  source_role: string;
  dest_role: string;
  elapsed_time: number;
  amount: number;
  source_anomaly: number;
  dest_anomaly: number;
}
```

4. **BFS Chain Summary** (`bfs_chain_summary.csv`):
```typescript
interface ChainSummaryRow {
  chain_id: string;
  seed_node: string;
  total_flow: number;
  num_transactions: number;
  depth: number;
  execution_time_span: number;
  mule_proportion: number;
}
```

5. **Confirmed Mule Chains** (`confirmed_mule_chains.csv`):
```typescript
interface MuleChainRow {
  chain_id: string;
  confirmed_mule_chain: number; // 0 or 1
  mule_score: number;
  cluster_label: number;
}
```

### Graph Construction Algorithm

**Step 1: Parse All CSVs**
```typescript
async function parseAllOutputs(files: PipelineOutputs): Promise<ParsedData> {
  const markovData = await parseCSV<MarkovRow>(files.markovSteadyStates);
  const bfsPathsData = await parseCSV<BFSPathRow>(files.bfsTransactionPaths);
  const chainSummaryData = await parseCSV<ChainSummaryRow>(files.bfsChainSummary);
  const muleChainData = await parseCSV<MuleChainRow>(files.confirmedMuleChains);
  
  return { markovData, bfsPathsData, chainSummaryData, muleChainData };
}
```

**Step 2: Build Node Map**
```typescript
function buildNodeMap(parsedData: ParsedData): Map<string, Node> {
  const nodeMap = new Map<string, Node>();
  
  // Extract unique accounts from BFS paths
  for (const row of parsedData.bfsPathsData) {
    if (!nodeMap.has(row.source)) {
      nodeMap.set(row.source, createNode(row.source, parsedData));
    }
    if (!nodeMap.has(row.destination)) {
      nodeMap.set(row.destination, createNode(row.destination, parsedData));
    }
  }
  
  return nodeMap;
}

function createNode(accountId: string, parsedData: ParsedData): Node {
  const markovEntry = parsedData.markovData.find(m => m.account_id === accountId);
  const anomalyScore = markovEntry?.anomaly_score ?? 0;
  
  // Calculate transaction metrics from BFS paths
  const incomingTxs = parsedData.bfsPathsData.filter(p => p.destination === accountId);
  const outgoingTxs = parsedData.bfsPathsData.filter(p => p.source === accountId);
  
  const totalInflow = incomingTxs.reduce((sum, tx) => sum + tx.amount, 0);
  const totalOutflow = outgoingTxs.reduce((sum, tx) => sum + tx.amount, 0);
  const transactionCount = incomingTxs.length + outgoingTxs.length;
  const inflowOutflowRatio = totalOutflow > 0 ? totalInflow / totalOutflow : totalInflow;
  
  // Check if node is in confirmed mule chain
  const isMule = parsedData.bfsPathsData.some(path => 
    (path.source === accountId || path.destination === accountId) &&
    parsedData.muleChainData.some(mule => 
      mule.chain_id === path.chain_id && mule.confirmed_mule_chain === 1
    )
  );
  
  return {
    id: accountId,
    label: accountId,
    position: new Vector3(0, 0, 0), // Will be set by layout algorithm
    size: Math.sqrt(transactionCount) * 2 + 5,
    color: isMule ? '#FF6F6F' : '#6FFAFF',
    anomalyScore,
    transactionCount,
    inflowOutflowRatio,
    totalInflow,
    totalOutflow,
    isMule
  };
}
```

**Step 3: Build Edge List**
```typescript
function buildEdgeList(parsedData: ParsedData): Edge[] {
  const edges: Edge[] = [];
  const muleChainIds = new Set(
    parsedData.muleChainData
      .filter(m => m.confirmed_mule_chain === 1)
      .map(m => m.chain_id)
  );
  
  for (const row of parsedData.bfsPathsData) {
    const isSuspicious = muleChainIds.has(row.chain_id);
    
    edges.push({
      id: `${row.source}-${row.destination}-${row.hop}`,
      source: row.source,
      target: row.destination,
      weight: row.amount,
      timestamp: row.elapsed_time,
      isSuspicious,
      color: isSuspicious ? 'rgba(255, 111, 111, 0.8)' : 'rgba(111, 250, 255, 0.3)'
    });
  }
  
  return edges;
}
```

**Step 4: Compute Layout**
```typescript
async function computeLayout(nodes: Node[], edges: Edge[]): Promise<Map<string, Vector3>> {
  // Offload to Web Worker for performance
  const worker = new Worker('/workers/force-layout.worker.js');
  
  return new Promise((resolve) => {
    worker.postMessage({ nodes, edges, config: DEFAULT_FORCE_CONFIG });
    
    worker.onmessage = (e) => {
      const positions = new Map(e.data.positions);
      resolve(positions);
      worker.terminate();
    };
  });
}
```

### Backend API Interface

**Endpoint**: `POST /api/pipeline/execute`

**Request**:
```typescript
interface PipelineExecuteRequest {
  file: File; // multipart/form-data
}
```

**Response**:
```typescript
interface PipelineExecuteResponse {
  jobId: string;
  status: 'queued' | 'running' | 'complete' | 'error';
  message: string;
}
```

**Status Polling Endpoint**: `GET /api/pipeline/status/:jobId`

**Response**:
```typescript
interface PipelineStatusResponse {
  jobId: string;
  status: 'queued' | 'running' | 'complete' | 'error';
  currentStage: 'markov' | 'bfs' | 'bglr' | null;
  stages: {
    markov: StageStatus;
    bfs: StageStatus;
    bglr: StageStatus;
  };
  outputs?: PipelineOutputs; // Only present when status === 'complete'
  error?: string; // Only present when status === 'error'
}
```

**Output Retrieval Endpoint**: `GET /api/pipeline/outputs/:jobId`

**Response**:
```typescript
interface PipelineOutputsResponse {
  jobId: string;
  files: {
    markovSteadyStates: string; // CSV content
    bfsTransactionPaths: string;
    bfsChainSummary: string;
    chainClusters: string;
    confirmedMuleChains: string;
  };
}
```


## Error Handling

### Error Categories and Recovery Strategies

#### 1. File Upload Errors

**Invalid File Type**:
- **Detection**: Check file extension in CSVUploader
- **User Feedback**: "Invalid file type. Please upload a CSV file."
- **Recovery**: Allow user to select a different file

**Missing Required Columns**:
- **Detection**: Parse first row and validate headers
- **User Feedback**: "CSV missing required columns: [list]. Expected: sender, receiver, amount, timestamp"
- **Recovery**: Display example CSV format, allow re-upload

**Malformed CSV Data**:
- **Detection**: Try-catch during CSV parsing
- **User Feedback**: "CSV parsing failed at row X: [error details]"
- **Recovery**: Suggest data validation, allow re-upload

**File Size Exceeded**:
- **Detection**: Check file.size before upload
- **User Feedback**: "File too large (XMB). Maximum size: 50MB"
- **Recovery**: Suggest data filtering or splitting

#### 2. Pipeline Execution Errors

**Backend Connection Failed**:
- **Detection**: Network error during API call
- **User Feedback**: "Unable to connect to processing pipeline. Check network connection."
- **Recovery**: Retry button with exponential backoff (3 attempts)

**Pipeline Stage Failure**:
- **Detection**: Status API returns error state
- **User Feedback**: "Processing failed at [stage name]: [error message]"
- **Recovery**: Display error details, allow re-upload with different data

**Timeout**:
- **Detection**: No status update for 5 minutes
- **User Feedback**: "Processing timeout. The pipeline may be overloaded."
- **Recovery**: Option to continue waiting or cancel job

#### 3. Visualization Errors

**Empty Graph Data**:
- **Detection**: Zero nodes or edges after parsing
- **User Feedback**: "No transaction data found in pipeline outputs."
- **Recovery**: Return to upload page, suggest checking input data

**WebGL Not Supported**:
- **Detection**: Check THREE.WebGLRenderer.isWebGLAvailable()
- **User Feedback**: "3D visualization requires WebGL support. Please use a modern browser."
- **Recovery**: Offer 2D fallback visualization (future enhancement)

**Performance Degradation**:
- **Detection**: FPS drops below 10 for 5 consecutive seconds
- **User Feedback**: "Performance warning: Graph may be too large. Consider filtering."
- **Recovery**: Auto-enable LOD rendering, suggest suspicious-only filter

**Memory Exhaustion**:
- **Detection**: Try-catch around large allocations
- **User Feedback**: "Insufficient memory to render graph. Try filtering to reduce size."
- **Recovery**: Force suspicious-only filter, reduce geometry detail

#### 4. Interaction Errors

**Invalid Node Selection**:
- **Detection**: Node ID not found in graph data
- **User Feedback**: Silent recovery (log warning to console)
- **Recovery**: Ignore click, maintain current state

**Raycasting Failure**:
- **Detection**: Exception during raycaster.intersectObjects()
- **User Feedback**: Silent recovery
- **Recovery**: Disable hover effects temporarily, retry on next frame

### Error Logging Strategy

**Client-Side Logging**:
```typescript
interface ErrorLog {
  timestamp: number;
  category: 'upload' | 'pipeline' | 'visualization' | 'interaction';
  severity: 'warning' | 'error' | 'critical';
  message: string;
  stack?: string;
  context: Record<string, any>;
}

function logError(error: ErrorLog): void {
  console.error('[Detectra]', error);
  
  // Send to analytics (future enhancement)
  if (error.severity === 'critical') {
    // Could send to error tracking service
  }
}
```

**User-Facing Error Display**:
- Toast notifications for transient errors (auto-dismiss after 5s)
- Modal dialogs for critical errors (require user acknowledgment)
- Inline error messages for form validation
- Error boundary component to catch React render errors

### Graceful Degradation

**Large Graph Handling**:
1. **>1000 nodes**: Switch to instanced rendering
2. **>5000 edges**: Disable edge animations
3. **>10000 nodes**: Force suspicious-only filter by default
4. **>20000 edges**: Show warning, offer to download data instead

**Browser Compatibility**:
- Detect WebGL2 support, fallback to WebGL1
- Detect touch support, adjust controls accordingly
- Detect screen size, adjust UI layout for mobile (future)

## Testing Strategy

### Testing Approach

This feature requires a dual testing strategy combining unit tests for specific logic and property-based tests for universal correctness guarantees.

**Unit Tests**: Focus on specific examples, edge cases, and integration points
- CSV parsing with various formats
- Error handling scenarios
- UI component rendering
- API integration mocking

**Property-Based Tests**: Verify universal properties across all inputs
- Graph construction correctness
- Layout algorithm invariants
- Filter operations preserve relationships
- Performance characteristics

### Testing Tools

**Unit Testing**:
- **Framework**: Vitest (already in project)
- **React Testing**: @testing-library/react
- **Mocking**: vitest mocks for API calls

**Property-Based Testing**:
- **Library**: fast-check (JavaScript PBT library)
- **Configuration**: Minimum 100 iterations per property test
- **Generators**: Custom generators for graph data structures

### Unit Test Coverage

**1. CSV Parsing Tests** (`src/utils/csv-parser.test.js`):
- Valid CSV with all required columns
- CSV with extra columns (should ignore)
- CSV with missing required columns (should error)
- CSV with malformed rows (should skip or error)
- Empty CSV (should return empty arrays)
- Large CSV (performance test)

**2. Graph Construction Tests** (`src/utils/graph-builder.test.js`):
- Single node, no edges
- Two nodes, one edge
- Disconnected components
- Self-loops (should handle or filter)
- Duplicate edges (should merge or keep separate)
- Missing node references in edges (should error)

**3. Component Rendering Tests**:
- CSVUploader: file selection, validation, error display
- ProcessingMonitor: stage transitions, progress updates
- TooltipOverlay: positioning, content display
- DetailPanel: transaction list, sorting, filtering
- FilterControls: toggle behavior, counter updates

**4. Integration Tests**:
- Full upload → processing → visualization flow (mocked backend)
- Error recovery flows
- State persistence across view transitions

### Property-Based Test Suite

**Test Configuration**:
```javascript
import fc from 'fast-check';

// Configure all property tests to run 100 iterations
fc.configureGlobal({ numRuns: 100 });
```

**Property Test Tags**:
Each property test must include a comment tag referencing the design property:
```javascript
// Feature: transaction-graph-visualization, Property 1: [property text]
```


## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system—essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: CSV File Type Validation

*For any* file selected for upload, if the file extension is not `.csv`, then the CSV_Uploader should reject the file and display an error message indicating invalid file type.

**Validates: Requirements 1.4**

### Property 2: CSV Column Validation

*For any* CSV file uploaded, if the file is missing any of the required columns (sender, receiver, amount, timestamp), then the CSV_Uploader should reject the file and display an error message listing the missing columns.

**Validates: Requirements 1.5**

### Property 3: Upload Triggers Pipeline

*For any* valid CSV file uploaded, the UI should trigger the Backend_Pipeline processing and receive a job ID for status tracking.

**Validates: Requirements 2.1**

### Property 4: File Content Preservation

*For any* file uploaded to the backend, the content sent should be byte-for-byte identical to the original file content (round-trip property).

**Validates: Requirements 2.2**

### Property 5: Progress Monitor State Mapping

*For any* pipeline processing state, the Progress_Monitor should display the current stage, show active processing indicators for running stages, and show completion status for completed stages.

**Validates: Requirements 3.1, 3.3, 3.4**

### Property 6: Pipeline Error Display

*For any* pipeline stage failure, the Progress_Monitor should display an error message that includes the name of the failed stage.

**Validates: Requirements 3.5**

### Property 7: Graph Data Mapping Completeness

*For any* parsed pipeline output, every unique account should have a corresponding Node in the graph, and every transaction should have a corresponding directed Edge from sender to receiver.

**Validates: Requirements 4.2, 4.3**

### Property 8: Edge Weight Proportionality

*For any* two edges in the graph, if edge A has a larger transaction amount than edge B, then edge A should have a larger visual weight (width) than edge B.

**Validates: Requirements 4.4**

### Property 9: Node Size Scaling

*For any* two nodes in the graph, if node A has higher account activity (transaction count) than node B, then node A should have a larger visual size than node B.

**Validates: Requirements 5.1**

### Property 10: Suspicious Edge Visual Distinction

*For any* edge in the graph, if the edge is marked as suspicious, then its color should be different from the color used for normal edges.

**Validates: Requirements 5.2, 5.3**

### Property 11: Tooltip Display on Hover

*For any* node or edge hover event, the Graph_Visualizer should display a tooltip containing all required metrics: for nodes (inflow/outflow ratio, transaction count, anomaly score), for edges (amount, timestamp, suspicious status).

**Validates: Requirements 6.1, 6.2, 6.3**

### Property 12: Tooltip Cleanup on Hover Exit

*For any* tooltip displayed, when the user moves the cursor away from the hovered element, the tooltip should be hidden.

**Validates: Requirements 6.4**

### Property 13: Zoom Level Bounds

*For any* zoom operation (mouse wheel or pinch), the resulting zoom level should remain within the defined minimum and maximum bounds.

**Validates: Requirements 7.4**

### Property 14: Node Click Detail Panel

*For any* node click event, the Graph_Visualizer should display a detail panel containing all transactions involving that account, separated into incoming and outgoing lists.

**Validates: Requirements 8.1, 8.2, 8.3**

### Property 15: Selected Node Highlighting

*For any* node selected (detail panel open), that node and all its connected edges should be visually highlighted (different from non-selected elements).

**Validates: Requirements 8.5**

### Property 16: Suspicious-Only Filter Correctness

*For any* graph with the suspicious-only filter active, all visible edges should be marked as suspicious, and all visible nodes should have at least one suspicious transaction.

**Validates: Requirements 9.2, 9.3**

### Property 17: Filter Count Accuracy

*For any* filter state, the displayed count of visible transactions should equal the actual number of visible edges in the graph.

**Validates: Requirements 9.5**

### Property 18: CSV Parsing Completeness

*For any* valid pipeline output CSV file (bfs_transaction_paths.csv, markov_steady_states.csv, confirmed_mule_chains.csv), parsing should successfully extract all required fields without data loss.

**Validates: Requirements 10.1, 10.2, 10.3**

### Property 19: Graph Construction from Parsed Data

*For any* set of parsed CSV data, the graph construction should produce a valid graph data structure where every edge references existing nodes (no dangling references).

**Validates: Requirements 10.4**

### Property 20: CSV Parsing Error Handling

*For any* malformed CSV file, the parsing function should fail gracefully and return an error message indicating the parsing failure (not crash or hang).

**Validates: Requirements 10.5**

### Property 21: Idle Rendering Performance

*For any* graph in idle state (no user interaction), the rendering frame rate should be at least 30 FPS when measured over a 5-second window.

**Validates: Requirements 11.3**

### Property 22: Interactive Rendering Performance

*For any* graph during active zoom or pan operations, the rendering frame rate should be at least 15 FPS when measured over the duration of the interaction.

**Validates: Requirements 11.4**

### Property 23: Async CSV Loading

*For any* CSV file being loaded and parsed, the UI main thread should remain responsive (able to process user input events within 100ms).

**Validates: Requirements 11.5**

