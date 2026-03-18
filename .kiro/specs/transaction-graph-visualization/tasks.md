# Implementation Plan: Transaction Graph Visualization

## Overview

This implementation plan creates an interactive 3D transaction graph visualization feature for the Detectra web UI. The feature enables fraud analysts to upload transaction CSV files, monitor real-time processing through the existing backend pipeline (MARKOV → BFS → BGLR2), and explore transaction networks through an immersive 3D graph interface.

The implementation integrates with the existing React application in the `web/` directory, leveraging Three.js (@react-three/fiber), Framer Motion, and the established Detectra design system (dark theme, cyan accents, glassmorphic elements). The backend pipeline remains completely unmodified.

## Tasks

- [x] 1. Set up project structure and core utilities
  - Create directory structure: `web/src/features/transaction-analysis/`
  - Create subdirectories: `components/`, `utils/`, `hooks/`, `workers/`
  - Install fast-check for property-based testing: `npm install --save-dev fast-check`
  - Create TypeScript interfaces file: `web/src/features/transaction-analysis/types.ts`
  - Define all data models from design: GraphData, Node, Edge, PipelineStatus, etc.
  - _Requirements: All requirements (foundational)_

- [x] 2. Implement CSV parsing and validation utilities
  - [x] 2.1 Create CSV parser utility
    - Implement `web/src/features/transaction-analysis/utils/csv-parser.ts`
    - Write `parseCSV<T>(content: string): T[]` function with generic type support
    - Handle malformed rows gracefully (skip or collect errors)
    - Support async parsing to prevent UI blocking
    - _Requirements: 10.1, 10.2, 10.3, 11.5_
  
  - [ ]* 2.2 Write property test for CSV parser
    - **Property 18: CSV Parsing Completeness**
    - **Validates: Requirements 10.1, 10.2, 10.3**
    - Use fast-check to generate valid CSV strings
    - Verify all rows are parsed without data loss
  
  - [x] 2.3 Create file validator utility
    - Implement `web/src/features/transaction-analysis/utils/file-validator.ts`
    - Write `validateFile(file: File): FileValidationResult` function
    - Check file extension (.csv only)
    - Check file size (max 50MB)
    - Validate required columns: sender, receiver, amount, timestamp
    - _Requirements: 1.4, 1.5_
  
  - [ ]* 2.4 Write property tests for file validation
    - **Property 1: CSV File Type Validation**
    - **Property 2: CSV Column Validation**
    - **Validates: Requirements 1.4, 1.5**
    - Generate files with various extensions and column sets
    - Verify correct rejection of invalid files

- [x] 3. Implement graph data construction logic
  - [x] 3.1 Create graph builder utility
    - Implement `web/src/features/transaction-analysis/utils/graph-builder.ts`
    - Write `buildGraphData(parsedData: ParsedData): GraphData` function
    - Implement `buildNodeMap()` to extract unique accounts and compute metrics
    - Implement `buildEdgeList()` to create directed edges from transactions
    - Calculate node sizes based on transaction count
    - Determine node colors based on mule status
    - Identify suspicious edges from confirmed mule chains
    - _Requirements: 4.2, 4.3, 4.4, 5.1, 5.2, 5.3, 10.4_
  
  - [ ]* 3.2 Write property tests for graph construction
    - **Property 7: Graph Data Mapping Completeness**
    - **Property 19: Graph Construction from Parsed Data**
    - **Validates: Requirements 4.2, 4.3, 10.4**
    - Generate random parsed data structures
    - Verify every account becomes a node, every transaction becomes an edge
    - Verify no dangling edge references
  
  - [ ]* 3.3 Write property tests for visual encoding
    - **Property 8: Edge Weight Proportionality**
    - **Property 9: Node Size Scaling**
    - **Property 10: Suspicious Edge Visual Distinction**
    - **Validates: Requirements 4.4, 5.1, 5.2, 5.3**
    - Generate graphs with varying transaction amounts and activity levels
    - Verify visual properties scale correctly

- [x] 4. Implement force-directed layout algorithm
  - [x] 4.1 Create Web Worker for layout computation
    - Implement `web/public/workers/force-layout.worker.js`
    - Implement force-directed algorithm with repulsion, attraction, center, and collision forces
    - Use Barnes-Hut approximation for O(n log n) complexity
    - Support configurable iteration count (default 300)
    - Post computed positions back to main thread
    - _Requirements: 4.6, 11.5_
  
  - [x] 4.2 Create layout hook
    - Implement `web/src/features/transaction-analysis/hooks/useForceLayout.ts`
    - Create React hook that spawns worker and manages layout computation
    - Handle worker lifecycle (creation, termination)
    - Provide loading state and error handling
    - _Requirements: 4.6_

- [x] 5. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 6. Implement backend API integration
  - [x] 6.1 Create API client utility
    - Implement `web/src/features/transaction-analysis/utils/api-client.ts`
    - Write `uploadFile(file: File): Promise<PipelineExecuteResponse>` function
    - Write `pollStatus(jobId: string): Promise<PipelineStatusResponse>` function
    - Write `fetchOutputs(jobId: string): Promise<PipelineOutputsResponse>` function
    - Implement exponential backoff for polling (2s, 4s, 8s, max 30s)
    - Handle network errors with retry logic (3 attempts)
    - _Requirements: 2.1, 2.2, 3.1, 3.2, 3.3, 3.4, 3.5_
  
  - [ ]* 6.2 Write property tests for API integration
    - **Property 3: Upload Triggers Pipeline**
    - **Property 4: File Content Preservation**
    - **Validates: Requirements 2.1, 2.2**
    - Mock API responses
    - Verify upload triggers job creation
    - Verify file content is not modified during upload

- [x] 7. Build CSV upload components
  - [x] 7.1 Create CSVUploader component
    - Implement `web/src/features/transaction-analysis/components/CSVUploader.tsx`
    - Create file input with drag-and-drop support
    - Display file validation errors inline
    - Show upload progress indicator
    - Style with Detectra theme (glassmorphic, cyan accents)
    - _Requirements: 1.3, 1.4, 1.5_
  
  - [x] 7.2 Create UploadPage component
    - Implement `web/src/features/transaction-analysis/components/UploadPage.tsx`
    - Integrate CSVUploader component
    - Handle file upload callback
    - Transition to processing view on successful upload
    - Display error messages for upload failures
    - _Requirements: 1.1, 1.2_

- [x] 8. Build processing monitor components
  - [x] 8.1 Create PipelineStageIndicator component
    - Implement `web/src/features/transaction-analysis/components/PipelineStageIndicator.tsx`
    - Display three stages: Markov, BFS, BGLR
    - Show status icons: pending, running (animated), complete, error
    - Display stage-specific messages
    - Style with Detectra theme
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_
  
  - [x] 8.2 Create ProcessingMonitor component
    - Implement `web/src/features/transaction-analysis/components/ProcessingMonitor.tsx`
    - Integrate PipelineStageIndicator for each stage
    - Poll backend API for status updates
    - Display estimated completion time
    - Handle pipeline errors with clear messaging
    - Transition to visualization view on completion
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5_
  
  - [ ]* 8.3 Write property tests for processing monitor
    - **Property 5: Progress Monitor State Mapping**
    - **Property 6: Pipeline Error Display**
    - **Validates: Requirements 3.1, 3.3, 3.4, 3.5**
    - Generate various pipeline states
    - Verify correct display of current stage and completion status
    - Verify error messages include failed stage name

- [x] 9. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 10. Build 3D graph rendering components
  - [x] 10.1 Create NodeRenderer component
    - Implement `web/src/features/transaction-analysis/components/NodeRenderer.tsx`
    - Render nodes as Three.js spheres using @react-three/fiber
    - Use InstancedMesh for graphs with ≥1000 nodes
    - Apply size scaling based on transaction count
    - Apply color based on mule status (cyan for normal, red for mule)
    - Add emissive glow for suspicious nodes
    - Handle hover and click events with raycasting
    - _Requirements: 4.2, 5.1, 5.2, 11.1, 11.2_
  
  - [x] 10.2 Create EdgeRenderer component
    - Implement `web/src/features/transaction-analysis/components/EdgeRenderer.tsx`
    - Render edges as lines or cylinders using Three.js
    - Use InstancedMesh for graphs with ≥5000 edges
    - Apply width scaling based on transaction amount (logarithmic)
    - Apply color based on suspicious status
    - Use QuadraticBezierCurve3 for curved edges
    - Handle hover events
    - _Requirements: 4.3, 4.4, 5.2, 5.3, 11.2_
  
  - [x] 10.3 Create GraphCanvas component
    - Implement `web/src/features/transaction-analysis/components/GraphCanvas.tsx`
    - Set up Three.js scene with @react-three/fiber Canvas
    - Integrate NodeRenderer and EdgeRenderer
    - Configure camera (PerspectiveCamera)
    - Add ambient and directional lighting
    - Apply Detectra theme colors to scene background
    - _Requirements: 4.1, 4.5_

- [x] 11. Implement graph interaction controls
  - [x] 11.1 Create InteractionController component
    - Implement `web/src/features/transaction-analysis/components/InteractionController.tsx`
    - Integrate OrbitControls from @react-three/drei
    - Configure zoom limits (min: 50, max: 2000)
    - Enable smooth damping (0.05)
    - Implement raycasting for hover and click detection
    - Support keyboard shortcuts: F (focus), R (reset), Space (toggle filter)
    - _Requirements: 7.1, 7.2, 7.3, 7.4_
  
  - [ ]* 11.2 Write property test for zoom bounds
    - **Property 13: Zoom Level Bounds**
    - **Validates: Requirements 7.4**
    - Generate random zoom operations
    - Verify zoom level stays within min/max bounds

- [x] 12. Build tooltip and detail panel components
  - [x] 12.1 Create TooltipOverlay component
    - Implement `web/src/features/transaction-analysis/components/TooltipOverlay.tsx`
    - Display tooltip on node hover with account metrics
    - Display tooltip on edge hover with transaction details
    - Position tooltip near cursor with 10px offset
    - Clamp tooltip to viewport bounds
    - Fade in/out with 150ms transition using Framer Motion
    - Style with Detectra glassmorphic theme
    - _Requirements: 6.1, 6.2, 6.3, 6.4_
  
  - [ ]* 12.2 Write property tests for tooltip
    - **Property 11: Tooltip Display on Hover**
    - **Property 12: Tooltip Cleanup on Hover Exit**
    - **Validates: Requirements 6.1, 6.2, 6.3, 6.4**
    - Simulate hover events
    - Verify tooltip displays with correct data
    - Verify tooltip hides on hover exit
  
  - [x] 12.3 Create DetailPanel component
    - Implement `web/src/features/transaction-analysis/components/DetailPanel.tsx`
    - Slide-in panel from right (400px width) using Framer Motion
    - Display selected node information
    - List all incoming transactions (scrollable)
    - List all outgoing transactions (scrollable)
    - Support sorting by amount and timestamp
    - Add close button
    - Style with Detectra glassmorphic theme
    - _Requirements: 8.1, 8.2, 8.3, 8.4_
  
  - [ ]* 12.4 Write property tests for detail panel
    - **Property 14: Node Click Detail Panel**
    - **Property 15: Selected Node Highlighting**
    - **Validates: Requirements 8.1, 8.2, 8.3, 8.5**
    - Simulate node click events
    - Verify detail panel displays with correct transactions
    - Verify selected node is highlighted

- [x] 13. Implement filtering functionality
  - [x] 13.1 Create FilterControls component
    - Implement `web/src/features/transaction-analysis/components/FilterControls.tsx`
    - Add toggle button for "All Transactions" / "Suspicious Only"
    - Display counter: "Showing X of Y transactions"
    - Add reset button to clear filters
    - Style with Detectra theme
    - _Requirements: 9.1, 9.5_
  
  - [x] 13.2 Implement filter logic in GraphCanvas
    - Update GraphCanvas to accept filterMode prop
    - Filter edges based on suspicious status
    - Filter nodes with no suspicious transactions when filter active
    - Update layout dynamically when filters change
    - _Requirements: 9.2, 9.3, 9.4_
  
  - [ ]* 13.3 Write property tests for filtering
    - **Property 16: Suspicious-Only Filter Correctness**
    - **Property 17: Filter Count Accuracy**
    - **Validates: Requirements 9.2, 9.3, 9.5**
    - Generate graphs with mixed suspicious/normal transactions
    - Verify filter shows only suspicious edges and connected nodes
    - Verify displayed count matches actual visible edges

- [x] 14. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

- [x] 15. Implement performance optimizations
  - [x] 15.1 Add level-of-detail (LOD) rendering
    - Implement LOD system in NodeRenderer for graphs >1000 nodes
    - Reduce sphere geometry detail when zoomed out
    - Switch to lower-poly meshes based on camera distance
    - _Requirements: 11.1_
  
  - [x] 15.2 Add instanced rendering for large graphs
    - Update NodeRenderer to use InstancedMesh for ≥1000 nodes
    - Update EdgeRenderer to use InstancedMesh for ≥5000 edges
    - Batch geometry updates for better performance
    - _Requirements: 11.2_
  
  - [ ]* 15.3 Write property tests for performance
    - **Property 21: Idle Rendering Performance**
    - **Property 22: Interactive Rendering Performance**
    - **Property 23: Async CSV Loading**
    - **Validates: Requirements 11.3, 11.4, 11.5**
    - Generate large graphs (1000+ nodes, 5000+ edges)
    - Measure FPS during idle and interaction
    - Verify UI remains responsive during CSV parsing

- [x] 16. Build root TransactionAnalysis component
  - [x] 16.1 Create TransactionAnalysis component
    - Implement `web/src/features/transaction-analysis/components/TransactionAnalysis.tsx`
    - Manage view state: upload, processing, visualization
    - Integrate UploadPage, ProcessingMonitor, and GraphCanvas
    - Handle state transitions between views
    - Implement error boundary for graceful error handling
    - _Requirements: All requirements (integration)_
  
  - [x] 16.2 Integrate into main App.jsx
    - Add navigation button "Upload & Analyze Transactions" to Navbar
    - Add route/conditional rendering for TransactionAnalysis component
    - Ensure consistent styling with existing Detectra UI
    - _Requirements: 1.1, 1.2_

- [x] 17. Implement error handling and recovery
  - [x] 17.1 Add error handling to all components
    - Implement try-catch blocks in async operations
    - Display user-friendly error messages
    - Add retry buttons for recoverable errors
    - Log errors to console with context
    - _Requirements: All requirements (error handling)_
  
  - [x] 17.2 Create error boundary component
    - Implement `web/src/features/transaction-analysis/components/ErrorBoundary.tsx`
    - Catch React render errors
    - Display fallback UI with error details
    - Provide "Return to Upload" button
    - _Requirements: All requirements (error handling)_
  
  - [ ]* 17.3 Write property test for error handling
    - **Property 20: CSV Parsing Error Handling**
    - **Validates: Requirements 10.5**
    - Generate malformed CSV data
    - Verify parsing fails gracefully with error message
    - Verify no crashes or hangs

- [x] 18. Final integration and polish
  - [x] 18.1 Add loading states and transitions
    - Add skeleton loaders for async operations
    - Use Framer Motion for smooth view transitions
    - Add loading spinners with Detectra theme
    - _Requirements: All requirements (UX polish)_
  
  - [x] 18.2 Optimize bundle size
    - Lazy load TransactionAnalysis feature with React.lazy()
    - Code-split Three.js components
    - Verify no unnecessary dependencies imported
    - _Requirements: Performance (general)_
  
  - [x] 18.3 Add accessibility features
    - Add ARIA labels to interactive elements
    - Ensure keyboard navigation works
    - Add focus indicators
    - Test with screen readers
    - _Requirements: Accessibility (general)_

- [x] 19. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for faster MVP
- Each task references specific requirements for traceability
- Checkpoints ensure incremental validation
- Property tests validate universal correctness properties using fast-check
- Unit tests validate specific examples and edge cases
- The backend pipeline (MARKOV, BFS, BGLR2) remains completely unmodified
- All code uses TypeScript/JavaScript as specified in the design document
- Integration with existing Detectra UI maintains consistent design language
