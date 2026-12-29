// Edge renderer component for transaction visualization
import React, { useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import type { Edge, Node } from '../types';

interface EdgeRendererProps {
    edges: Edge[];
    nodes: Node[];
    hoveredEdge: Edge | null;
    onEdgeHover: (edge: Edge | null) => void;
}

export default function EdgeRenderer({
    edges,
    nodes,
    hoveredEdge,
    onEdgeHover
}: EdgeRendererProps) {
    const useInstanced = edges.length >= 5000;

    // Create node position lookup
    const nodePositions = useMemo(() => {
        const map = new Map<string, THREE.Vector3>();
        nodes.forEach(node => {
            map.set(node.id, new THREE.Vector3(node.position.x, node.position.y, node.position.z));
        });
        return map;
    }, [nodes]);

    if (useInstanced) {
        return (
            <InstancedEdges
                edges={edges}
                nodePositions={nodePositions}
                hoveredEdge={hoveredEdge}
            />
        );
    }

    return (
        <group>
            {edges.map(edge => (
                <IndividualEdge
                    key={edge.id}
                    edge={edge}
                    nodePositions={nodePositions}
                    isHovered={hoveredEdge?.id === edge.id}
                    onEdgeHover={onEdgeHover}
                />
            ))}
        </group>
    );
}

// Individual edge component for small graphs
function IndividualEdge({
    edge,
    nodePositions,
    isHovered,
    onEdgeHover
}: {
    edge: Edge;
    nodePositions: Map<string, THREE.Vector3>;
    isHovered: boolean;
    onEdgeHover: (edge: Edge | null) => void;
}) {
    const sourcePos = nodePositions.get(edge.source);
    const targetPos = nodePositions.get(edge.target);

    if (!sourcePos || !targetPos) return null;

    // Calculate edge geometry
    const points = useMemo(() => paymentCurve(sourcePos, targetPos).getPoints(50), [sourcePos, targetPos]);

    const lineGeometry = useMemo(() => {
        const geometry = new THREE.BufferGeometry().setFromPoints(points);
        return geometry;
    }, [points]);

    // Calculate line width based on transaction amount (logarithmic)
    const lineWidth = Math.log(edge.weight + 1) * 0.5 + 0.5;
    const opacity = isHovered ? 1 : (edge.isSuspicious ? 0.8 : 0.3);

    return (
        <line
            geometry={lineGeometry}
            onPointerOver={() => onEdgeHover(edge)}
            onPointerOut={() => onEdgeHover(null)}
        >
            <lineBasicMaterial
                color={edge.color}
                linewidth={lineWidth}
                transparent
                opacity={opacity}
            />
        </line>
    );
}

// Instanced edges for large graphs
function InstancedEdges({
    edges,
    nodePositions,
    hoveredEdge
}: {
    edges: Edge[];
    nodePositions: Map<string, THREE.Vector3>;
    hoveredEdge: Edge | null;
}) {
    const meshRef = React.useRef<THREE.InstancedMesh>(null);

    React.useLayoutEffect(() => {
        if (!meshRef.current) return;

        const tempObject = new THREE.Object3D();
        const tempColor = new THREE.Color();

        edges.forEach((edge, i) => {
            const sourcePos = nodePositions.get(edge.source);
            const targetPos = nodePositions.get(edge.target);

            if (!sourcePos || !targetPos) return;

            // Position cylinder between source and target
            const midPoint = new THREE.Vector3()
                .addVectors(sourcePos, targetPos)
                .multiplyScalar(0.5);

            tempObject.position.copy(midPoint);

            // Orient cylinder toward target
            const direction = new THREE.Vector3().subVectors(targetPos, sourcePos);
            const length = direction.length();
            tempObject.lookAt(targetPos);
            tempObject.rotateX(Math.PI / 2);

            // Scale based on distance and weight
            const width = Math.log(edge.weight + 1) * 0.2 + 0.2;
            tempObject.scale.set(width, length, width);

            tempObject.updateMatrix();
            meshRef.current!.setMatrixAt(i, tempObject.matrix);

            // Set color
            const isHovered = hoveredEdge?.id === edge.id;
            tempColor.set(edge.color);
            if (isHovered) {
                tempColor.multiplyScalar(1.5);
            }
            meshRef.current!.setColorAt(i, tempColor);
        });

        meshRef.current.instanceMatrix.needsUpdate = true;
        if (meshRef.current.instanceColor) {
            meshRef.current.instanceColor.needsUpdate = true;
        }
    }, [edges, nodePositions, hoveredEdge]);

    return (
        <instancedMesh ref={meshRef} args={[undefined, undefined, edges.length]}>
            <cylinderGeometry args={[1, 1, 1, 8]} />
            <meshBasicMaterial transparent opacity={0.6} />
        </instancedMesh>
    );
}

function paymentCurve(start: THREE.Vector3, end: THREE.Vector3, straight = false) {
    const mid = start.clone().lerp(end, .5);
    const delta = end.clone().sub(start);
    if (!straight) mid.add(new THREE.Vector3(-delta.y, delta.x, 0).normalize().multiplyScalar(delta.length() * .1));
    return new THREE.QuadraticBezierCurve3(start, mid, end);
}

// One point per visible payment, moving from payer to recipient at a common illustrative speed.
export function PaymentDirections({edges, nodes, selected}: {edges: Edge[], nodes: Node[], selected: string | null}) {
    const buffer = React.useRef<THREE.BufferAttribute>(null);
    const curves = useMemo(() => {
        const positions = new Map(nodes.map(n => [n.id, new THREE.Vector3(n.position.x, n.position.y, n.position.z)]));
        return edges.flatMap(edge => {
            if (selected && edge.source !== selected && edge.target !== selected) return [];
            const src = positions.get(edge.source), dst = positions.get(edge.target);
            return src && dst ? [paymentCurve(src, dst, edges.length >= 5000)] : [];
        });
    }, [edges, nodes, selected]);
    const points = useMemo(() => new Float32Array(curves.length * 3), [curves]);
    const point = useMemo(() => new THREE.Vector3(), []);
    useFrame(({clock}) => {
        if (!buffer.current) return;
        curves.forEach((curve,i) => {
            curve.getPoint((clock.elapsedTime / 2.5 + i * .37) % 1, point);
            buffer.current!.setXYZ(i, point.x, point.y, point.z);
        });
        buffer.current.needsUpdate = true;
    });
    return <points frustumCulled={false} raycast={()=>null}>
        <bufferGeometry>
            <bufferAttribute ref={buffer} attach="attributes-position" args={[points,3]} />
        </bufferGeometry>
        <pointsMaterial color="#ffcf78" size={4} sizeAttenuation={false} />
    </points>;
}
