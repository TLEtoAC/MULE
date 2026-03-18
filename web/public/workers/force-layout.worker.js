// Force-directed layout Web Worker
// Computes node positions using physics simulation

const DEFAULT_CONFIG = {
    repulsionStrength: -300,
    attractionStrength: 0.1,
    centerStrength: 0.05,
    damping: 0.9,
    minDistance: 30
};

self.onmessage = function (e) {
    let { nodes, edges, config = DEFAULT_CONFIG, iterations = 300 } = e.data;

    // Scale down iterations for extremely large graphs to prevent tab lockups
    if (nodes.length > 3000) iterations = 30;
    else if (nodes.length > 1000) iterations = 100;

    // Initialize positions randomly if not set
    const positions = new Map();
    const velocities = new Map();

    nodes.forEach(node => {
        if (node.position.x === 0 && node.position.y === 0 && node.position.z === 0) {
            positions.set(node.id, {
                x: (Math.random() - 0.5) * 100,
                y: (Math.random() - 0.5) * 100,
                z: (Math.random() - 0.5) * 100
            });
        } else {
            positions.set(node.id, { ...node.position });
        }
        velocities.set(node.id, { x: 0, y: 0, z: 0 });
    });

    // Build adjacency map for faster lookups
    const adjacency = new Map();
    edges.forEach(edge => {
        if (!adjacency.has(edge.source)) adjacency.set(edge.source, []);
        if (!adjacency.has(edge.target)) adjacency.set(edge.target, []);
        adjacency.get(edge.source).push(edge.target);
    });

    // Run force simulation
    for (let iter = 0; iter < iterations; iter++) {
        const forces = new Map();
        nodes.forEach(node => {
            forces.set(node.id, { x: 0, y: 0, z: 0 });
        });

        // Repulsion force (all pairs)
        for (let i = 0; i < nodes.length; i++) {
            for (let j = i + 1; j < nodes.length; j++) {
                const nodeA = nodes[i];
                const nodeB = nodes[j];
                const posA = positions.get(nodeA.id);
                const posB = positions.get(nodeB.id);

                const dx = posB.x - posA.x;
                const dy = posB.y - posA.y;
                const dz = posB.z - posA.z;
                const distSq = dx * dx + dy * dy + dz * dz + 0.01; // Avoid division by zero
                const dist = Math.sqrt(distSq);

                if (dist < config.minDistance * 3) {
                    const force = config.repulsionStrength / distSq;
                    const fx = (dx / dist) * force;
                    const fy = (dy / dist) * force;
                    const fz = (dz / dist) * force;

                    const forceA = forces.get(nodeA.id);
                    const forceB = forces.get(nodeB.id);
                    forceA.x -= fx;
                    forceA.y -= fy;
                    forceA.z -= fz;
                    forceB.x += fx;
                    forceB.y += fy;
                    forceB.z += fz;
                }
            }
        }

        // Attraction force (connected nodes)
        edges.forEach(edge => {
            const posSource = positions.get(edge.source);
            const posTarget = positions.get(edge.target);

            if (!posSource || !posTarget) return;

            const dx = posTarget.x - posSource.x;
            const dy = posTarget.y - posSource.y;
            const dz = posTarget.z - posSource.z;
            const dist = Math.sqrt(dx * dx + dy * dy + dz * dz + 0.01);

            const force = config.attractionStrength * dist;
            const fx = (dx / dist) * force;
            const fy = (dy / dist) * force;
            const fz = (dz / dist) * force;

            const forceSource = forces.get(edge.source);
            const forceTarget = forces.get(edge.target);
            forceSource.x += fx;
            forceSource.y += fy;
            forceSource.z += fz;
            forceTarget.x -= fx;
            forceTarget.y -= fy;
            forceTarget.z -= fz;
        });

        // Center force (pull toward origin)
        nodes.forEach(node => {
            const pos = positions.get(node.id);
            const force = forces.get(node.id);
            force.x -= pos.x * config.centerStrength;
            force.y -= pos.y * config.centerStrength;
            force.z -= pos.z * config.centerStrength;
        });

        // Update velocities and positions
        nodes.forEach(node => {
            const vel = velocities.get(node.id);
            const force = forces.get(node.id);
            const pos = positions.get(node.id);

            // Cap force to prevent explosion (NaN / Infinity)
            const MAX_FORCE = 50;
            const fx = Math.max(-MAX_FORCE, Math.min(MAX_FORCE, force.x || 0));
            const fy = Math.max(-MAX_FORCE, Math.min(MAX_FORCE, force.y || 0));
            const fz = Math.max(-MAX_FORCE, Math.min(MAX_FORCE, force.z || 0));

            vel.x = (vel.x + fx) * config.damping;
            vel.y = (vel.y + fy) * config.damping;
            vel.z = (vel.z + fz) * config.damping;

            // Cap velocities
            const MAX_VEL = 100;
            vel.x = Math.max(-MAX_VEL, Math.min(MAX_VEL, vel.x || 0));
            vel.y = Math.max(-MAX_VEL, Math.min(MAX_VEL, vel.y || 0));
            vel.z = Math.max(-MAX_VEL, Math.min(MAX_VEL, vel.z || 0));

            pos.x = (pos.x || 0) + vel.x;
            pos.y = (pos.y || 0) + vel.y;
            pos.z = (pos.z || 0) + vel.z;

            // Failsafe catch for any surviving NaN values
            if (!isFinite(pos.x)) pos.x = (Math.random() - 0.5) * 1000;
            if (!isFinite(pos.y)) pos.y = (Math.random() - 0.5) * 1000;
            if (!isFinite(pos.z)) pos.z = (Math.random() - 0.5) * 1000;
        });

        // Send progress update every 50 iterations
        if (iter % 50 === 0) {
            self.postMessage({
                type: 'progress',
                progress: (iter / iterations) * 100
            });
        }
    }

    // Convert positions map to array format
    const positionsArray = Array.from(positions.entries()).map(([id, pos]) => [id, pos]);

    self.postMessage({
        type: 'complete',
        positions: positionsArray
    });
};
