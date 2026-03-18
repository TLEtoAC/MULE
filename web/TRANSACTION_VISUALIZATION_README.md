# Transaction Graph Visualization Feature

## 📖 Documentation Index

This feature adds interactive 3D transaction graph visualization to the Detectra web UI. Choose the guide that fits your needs:

### 🚀 [QUICK_START.md](../QUICK_START.md)
**Start here if you want to:**
- Run the feature immediately
- See it in action with mock data
- Understand basic controls
- Get up and running in 5 minutes

**Contents:**
- 3-step setup
- Mouse and keyboard controls
- Visual guide (colors, sizes)
- Backend API requirements
- Troubleshooting tips

---

### 📚 [LEARNING_GUIDE.md](../LEARNING_GUIDE.md)
**Read this if you want to:**
- Understand how it works under the hood
- Learn React, Three.js, and graph algorithms
- Extend or customize the feature
- Debug issues effectively

**Contents:**
- Core concepts explained
- Data flow walkthrough
- Component architecture
- Force-directed layout algorithm
- Performance techniques
- Common patterns
- Testing guide

---

### 🔧 [TRANSACTION_VISUALIZATION_GUIDE.md](../TRANSACTION_VISUALIZATION_GUIDE.md)
**Reference this for:**
- Complete technical documentation
- API specifications
- Architecture diagrams
- Customization options
- Advanced troubleshooting

**Contents:**
- Full architecture overview
- Directory structure
- Component interfaces
- Backend API requirements
- Performance optimization details
- Next steps and enhancements

---

## 🎯 Quick Links

### For Users
- **How to use:** See QUICK_START.md → "For End Users"
- **Controls:** QUICK_START.md → "Controls"
- **Troubleshooting:** QUICK_START.md → "Troubleshooting"

### For Developers
- **Setup:** QUICK_START.md → "Step 1-2"
- **Architecture:** LEARNING_GUIDE.md → "Component Architecture"
- **API Integration:** TRANSACTION_VISUALIZATION_GUIDE.md → "Backend API Requirements"
- **Extending:** LEARNING_GUIDE.md → "Extending the Feature"

### For Learners
- **Concepts:** LEARNING_GUIDE.md → "Core Concepts"
- **Algorithms:** LEARNING_GUIDE.md → "Graph Algorithms"
- **Patterns:** LEARNING_GUIDE.md → "Common Patterns"
- **Performance:** LEARNING_GUIDE.md → "Performance Techniques"

---

## 📁 Project Structure

```
web/src/features/transaction-analysis/
├── components/          # React components
├── utils/              # Business logic
├── hooks/              # React hooks
└── types.ts            # TypeScript definitions

web/public/workers/     # Web Workers
└── force-layout.worker.js

Documentation/
├── QUICK_START.md              # Get started fast
├── LEARNING_GUIDE.md           # Learn how it works
└── TRANSACTION_VISUALIZATION_GUIDE.md  # Technical reference
```

---

## ✨ Feature Highlights

- ✅ **CSV Upload** - Drag-and-drop with validation
- ✅ **Real-Time Monitoring** - Watch pipeline progress
- ✅ **3D Visualization** - Interactive graph with Three.js
- ✅ **Smart Filtering** - Focus on suspicious activity
- ✅ **Performance** - Handles 1000+ nodes smoothly
- ✅ **Error Handling** - Graceful failure recovery
- ✅ **Mock API** - Test without backend

---

## 🎓 Learning Path

**Beginner:**
1. Read QUICK_START.md
2. Run the feature with mock data
3. Explore the UI and controls

**Intermediate:**
1. Read LEARNING_GUIDE.md → "Core Concepts"
2. Read LEARNING_GUIDE.md → "Data Flow Explained"
3. Explore the component files

**Advanced:**
1. Read LEARNING_GUIDE.md → "Graph Algorithms"
2. Read LEARNING_GUIDE.md → "Performance Techniques"
3. Read TRANSACTION_VISUALIZATION_GUIDE.md
4. Implement backend API
5. Extend with new features

---

## 🔗 Related Files

### Spec Files
- `.kiro/specs/transaction-graph-visualization/requirements.md` - Feature requirements
- `.kiro/specs/transaction-graph-visualization/design.md` - Technical design
- `.kiro/specs/transaction-graph-visualization/tasks.md` - Implementation tasks

### Backend Pipeline
- `readme.md` - Backend pipeline documentation
- `MARKOV/markow_2nd.py` - Anomaly detection
- `BFS/bfs2.py` - Chain tracing
- `BGLR2/run_pipeline.py` - GNN classification

---

## 💬 Need Help?

1. **Check the guides** - Most questions are answered in the docs
2. **Browser console** - Look for error messages
3. **Network tab** - Check API calls
4. **React DevTools** - Inspect component state

---

## 🎉 You're Ready!

Pick a guide and start exploring. The feature is fully implemented and ready to use with mock data. When you're ready to connect to the real backend, follow the API integration guide in TRANSACTION_VISUALIZATION_GUIDE.md.

Happy visualizing! 🚀
