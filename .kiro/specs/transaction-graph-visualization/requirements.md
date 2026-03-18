# Requirements Document

## Introduction

This document specifies requirements for an Interactive Transaction Graph Visualization & CSV Upload feature that extends the existing Detectra web UI. The feature enables users to upload transaction CSV files, monitor real-time processing through the backend pipeline, and visualize transaction flows as an interactive 3D graph with enhanced insights for fraud detection.

## Glossary

- **UI**: The React-based web application in the web folder
- **Backend_Pipeline**: The three-stage processing system consisting of Markov computation, BFS tracing, and BGLR GNN analysis
- **CSV_Uploader**: Component that handles file upload functionality
- **Progress_Monitor**: Component that displays real-time processing status
- **Graph_Visualizer**: Component that renders the interactive 3D transaction graph
- **Node**: Visual representation of a bank account in the graph
- **Edge**: Visual representation of a transaction between two accounts
- **Transaction_Data**: CSV file containing transaction records with sender, receiver, amount, and timestamp
- **Pipeline_Stage**: One of three processing phases: preprocessing (Markov), graph construction (BFS), or model inference (BGLR)
- **Suspicious_Transaction**: Transaction flagged by the Backend_Pipeline as potentially illicit
- **Account_Activity**: Metrics including transaction count, inflow/outflow ratio, and balance for a specific account

## Requirements

### Requirement 1: CSV Upload Page

**User Story:** As a fraud analyst, I want to access a dedicated page for uploading transaction data, so that I can analyze new transaction datasets.

#### Acceptance Criteria

1. THE UI SHALL provide a navigation button labeled "Upload & Analyze Transactions" accessible from the main interface
2. WHEN the navigation button is clicked, THE UI SHALL display a dedicated CSV upload page
3. THE CSV_Uploader SHALL accept CSV files with transaction data
4. WHEN a non-CSV file is selected, THE CSV_Uploader SHALL display an error message indicating invalid file type
5. THE CSV_Uploader SHALL validate that uploaded CSV files contain required columns: sender, receiver, amount, and timestamp

### Requirement 2: Backend Pipeline Integration

**User Story:** As a fraud analyst, I want the system to automatically process uploaded CSV files through the detection pipeline, so that I can obtain analysis results without manual intervention.

#### Acceptance Criteria

1. WHEN a valid CSV file is uploaded, THE UI SHALL trigger the Backend_Pipeline processing
2. THE UI SHALL send the uploaded file to the Backend_Pipeline without modifying the file contents
3. THE UI SHALL NOT alter the Backend_Pipeline implementation or configuration
4. WHEN the Backend_Pipeline completes processing, THE UI SHALL retrieve the output files: markov_steady_states.csv, bfs_transaction_paths.csv, bfs_chain_summary.csv, chain_clusters.csv, and confirmed_mule_chains.csv

### Requirement 3: Real-Time Processing Visualization

**User Story:** As a fraud analyst, I want to see real-time progress of the pipeline processing, so that I understand which stage is executing and can estimate completion time.

#### Acceptance Criteria

1. WHEN the Backend_Pipeline is processing, THE Progress_Monitor SHALL display the current Pipeline_Stage
2. THE Progress_Monitor SHALL indicate completion status for each of the three Pipeline_Stages: Markov Steady-State Computation, N-Hop Deep BFS Tracer, and BGLR GNN Pipeline
3. WHILE a Pipeline_Stage is executing, THE Progress_Monitor SHALL display a visual indicator showing active processing
4. WHEN a Pipeline_Stage completes, THE Progress_Monitor SHALL update to show completion status
5. IF a Pipeline_Stage fails, THEN THE Progress_Monitor SHALL display an error message with the failed stage name

### Requirement 4: Graph Structure Visualization

**User Story:** As a fraud analyst, I want to visualize transaction flows as an interactive graph, so that I can understand the relationships between accounts.

#### Acceptance Criteria

1. WHEN the Backend_Pipeline completes processing, THE Graph_Visualizer SHALL render an interactive 3D graph
2. THE Graph_Visualizer SHALL represent each bank account as a Node
3. THE Graph_Visualizer SHALL represent each transaction as a directed Edge from sender to receiver
4. THE Graph_Visualizer SHALL set Edge weight proportional to transaction amount
5. THE Graph_Visualizer SHALL use Three.js with @react-three/fiber and @react-three/drei for 3D rendering
6. THE Graph_Visualizer SHALL position Nodes using a force-directed layout algorithm

### Requirement 5: Visual Encoding of Transaction Attributes

**User Story:** As a fraud analyst, I want visual cues to distinguish normal and suspicious transactions, so that I can quickly identify areas requiring investigation.

#### Acceptance Criteria

1. THE Graph_Visualizer SHALL scale Node size based on Account_Activity level
2. THE Graph_Visualizer SHALL color Edges representing normal transactions differently from Suspicious_Transactions
3. THE Graph_Visualizer SHALL use a distinct color for Edges identified as Suspicious_Transactions by the Backend_Pipeline
4. THE Graph_Visualizer SHALL apply visual styling consistent with the existing Detectra UI theme using cyan (#6FFAFF) and dark backgrounds

### Requirement 6: Interactive Hover Information

**User Story:** As a fraud analyst, I want to see detailed metrics when hovering over graph elements, so that I can inspect specific accounts and transactions without leaving the visualization.

#### Acceptance Criteria

1. WHEN a user hovers over a Node, THE Graph_Visualizer SHALL display a tooltip with Account_Activity metrics
2. THE tooltip SHALL include inflow/outflow ratio, transaction count, and anomaly score
3. WHEN a user hovers over an Edge, THE Graph_Visualizer SHALL display transaction amount, timestamp, and suspicious status
4. THE Graph_Visualizer SHALL hide the tooltip when the user moves the cursor away from the element

### Requirement 7: Graph Navigation Controls

**User Story:** As a fraud analyst, I want to zoom and pan across the graph, so that I can explore large transaction networks effectively.

#### Acceptance Criteria

1. THE Graph_Visualizer SHALL support mouse wheel zoom to scale the view in and out
2. THE Graph_Visualizer SHALL support click-and-drag panning to move the viewport
3. THE Graph_Visualizer SHALL maintain smooth animation during zoom and pan operations using Framer Motion
4. THE Graph_Visualizer SHALL set reasonable minimum and maximum zoom limits to prevent disorientation

### Requirement 8: Node Drill-Down Interaction

**User Story:** As a fraud analyst, I want to click on accounts to see detailed activity, so that I can investigate specific accounts in depth.

#### Acceptance Criteria

1. WHEN a user clicks on a Node, THE Graph_Visualizer SHALL display a detailed panel with complete account information
2. THE detailed panel SHALL include all transactions involving the selected account
3. THE detailed panel SHALL display incoming and outgoing transaction lists separately
4. THE detailed panel SHALL include a close button to return to the graph view
5. THE Graph_Visualizer SHALL highlight the selected Node and its connected Edges while the detailed panel is open

### Requirement 9: Transaction Filtering

**User Story:** As a fraud analyst, I want to filter the graph to show only suspicious transactions, so that I can focus on high-risk activity.

#### Acceptance Criteria

1. THE Graph_Visualizer SHALL provide a filter control to toggle between all transactions and Suspicious_Transactions only
2. WHEN the suspicious-only filter is active, THE Graph_Visualizer SHALL hide Edges representing normal transactions
3. WHEN the suspicious-only filter is active, THE Graph_Visualizer SHALL hide Nodes with no Suspicious_Transactions
4. THE Graph_Visualizer SHALL update the layout dynamically when filters are applied
5. THE Graph_Visualizer SHALL display a count of visible versus total transactions based on active filters

### Requirement 10: Data Parsing and Graph Construction

**User Story:** As a developer, I want the system to parse pipeline output files and construct graph data structures, so that the visualization can render accurately.

#### Acceptance Criteria

1. THE UI SHALL parse bfs_transaction_paths.csv to extract Edge data including source, destination, amount, and timestamp
2. THE UI SHALL parse markov_steady_states.csv to extract Node anomaly scores
3. THE UI SHALL parse confirmed_mule_chains.csv to identify Suspicious_Transactions
4. THE UI SHALL construct a graph data structure with Nodes and Edges before rendering
5. WHEN parsing fails due to malformed CSV data, THEN THE UI SHALL display an error message indicating the parsing failure

### Requirement 11: Performance Optimization for Large Graphs

**User Story:** As a fraud analyst, I want the visualization to remain responsive with large transaction datasets, so that I can analyze complex networks without performance degradation.

#### Acceptance Criteria

1. WHERE the graph contains more than 1000 Nodes, THE Graph_Visualizer SHALL implement level-of-detail rendering
2. WHERE the graph contains more than 5000 Edges, THE Graph_Visualizer SHALL use instanced rendering for Edge geometry
3. THE Graph_Visualizer SHALL render at minimum 30 frames per second during idle state
4. THE Graph_Visualizer SHALL maintain minimum 15 frames per second during active zoom and pan operations
5. THE Graph_Visualizer SHALL load and parse CSV files asynchronously to prevent UI blocking
