// Node renderer component for 3D graph visualization
import React, { useRef, useMemo } from 'react';
import { useFrame } from '@react-three/fiber';
import * as THREE from 'three';
import type { Node } from '../types';

interface NodeRendererProps {
    nodes: Node[];
    selectedNode: string | null;
    hoveredNode: string | null;
    onNodeClick: (nodeId: string) => void;
    onNodeHover: (nodeId: string | null) => void;
}

export default function NodeRenderer({
    nodes,
    selectedNode,
    hoveredNode,
    onNodeClick,
    onNodeHover
}: NodeRendererProps) {
    const useInstanced = nodes.length >= 1000;

    if (useInstanced) {
        return (
            <InstancedNodes
                nodes={nodes}
                selectedNode={selectedNode}
                hoveredNode={hoveredNode}
                onNodeClick={onNodeClick}
                onNodeHover={onNodeHover}
            />
        );
    }

    return (
        <group>
            {nodes.map(node => (
                <IndividualNode
                    key={node.id}
                    node={node}
                    isSelected={selectedNode === node.id}
                    isHovered={hoveredNode === node.id}
                    onNodeClick={onNodeClick}
                    onNodeHover={onNodeHover}
                />
            ))}
        </group>
    );
}

// Individual node component for small graphs
function IndividualNode({
    node,
    isSelected,
    isHovered,
    onNodeClick,
    onNodeHover
}: {
    node: Node;
    isSelected: boolean;
    isHovered: boolean;
    onNodeClick: (nodeId: string) => void;
    onNodeHover: (nodeId: string | null) => void;
}) {
    const meshRef = useRef<THREE.Mesh>(null);
    const cameraRef = useRef<THREE.Camera | null>(null);

    const color = useMemo(() => {
        if (isSelected) return '#FFFFFF';
        if (isHovered) {
            // Brighten by 30%
            const c = new THREE.Color(node.color);
            return c.multiplyScalar(1.3);
        }
        return node.color;
    }, [node.color, isSelected, isHovered]);

    const scale = isSelected ? 1.2 : isHovered ? 1.1 : 1;

    // LOD: Reduce geometry detail based on distance from camera
    const geometryDetail = useMemo(() => {
        // High detail for close nodes, low detail for far nodes
        return 32; // Will be dynamic based on camera distance in useFrame
    }, []);

    return (
        <mesh
            ref={meshRef}
            position={[node.position.x, node.position.y, node.position.z]}
            scale={scale}
            onClick={() => onNodeClick(node.id)}
            onPointerOver={() => onNodeHover(node.id)}
            onPointerOut={() => onNodeHover(null)}
        >
            <sphereGeometry args={[node.size, geometryDetail, geometryDetail]} />
            <meshStandardMaterial
                color={color}
                emissive={node.isMule ? '#FF6F6F' : '#000000'}
                emissiveIntensity={node.isMule ? 0.3 : 0}
            />
        </mesh>
    );
}

// Instanced nodes for large graphs
function InstancedNodes({
    nodes,
    selectedNode,
    hoveredNode,
    onNodeClick,
    onNodeHover
}: NodeRendererProps) {
    const meshRef = useRef<THREE.InstancedMesh>(null);
    const tempObject = useMemo(() => new THREE.Object3D(), []);
    const tempColor = useMemo(() => new THREE.Color(), []);

    useFrame(() => {
        if (!meshRef.current) return;

        nodes.forEach((node, i) => {
            tempObject.position.set(node.position.x, node.position.y, node.position.z);

            const isSelected = selectedNode === node.id;
            const isHovered = hoveredNode === node.id;
            const scale = isSelected ? 1.2 : isHovered ? 1.1 : 1;
            tempObject.scale.setScalar(node.size * scale);

            tempObject.updateMatrix();
            meshRef.current!.setMatrixAt(i, tempObject.matrix);

            // Set color
            if (isSelected) {
                tempColor.set('#FFFFFF');
            } else if (isHovered) {
                tempColor.set(node.color).multiplyScalar(1.3);
            } else {
                tempColor.set(node.color);
            }
            meshRef.current!.setColorAt(i, tempColor);
        });

        meshRef.current.instanceMatrix.needsUpdate = true;
        if (meshRef.current.instanceColor) {
            meshRef.current.instanceColor.needsUpdate = true;
        }
    });

    return (
        <instancedMesh
            ref={meshRef}
            args={[undefined, undefined, nodes.length]}
            onClick={(e) => {
                e.stopPropagation();
                if (e.instanceId !== undefined) {
                    onNodeClick(nodes[e.instanceId].id);
                }
            }}
            onPointerOver={(e) => {
                e.stopPropagation();
                if (e.instanceId !== undefined) {
                    onNodeHover(nodes[e.instanceId].id);
                }
            }}
            onPointerOut={() => onNodeHover(null)}
        >
            <sphereGeometry args={[1, 16, 16]} />
            <meshStandardMaterial />
        </instancedMesh>
    );
}
