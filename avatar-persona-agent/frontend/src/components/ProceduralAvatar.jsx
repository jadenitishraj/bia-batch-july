import { useFrame } from '@react-three/fiber'
import { useRef } from 'react'
import { Shape } from 'three'

// One rounded smile. Only its height changes as the avatar speaks.
const smile = new Shape()
smile.moveTo(-0.25, 0)
smile.bezierCurveTo(-0.25, 0.05, -0.16, -0.01, 0, -0.01)
smile.bezierCurveTo(0.16, -0.01, 0.25, 0.05, 0.25, 0)
smile.bezierCurveTo(0.24, -0.13, 0.13, -0.21, 0, -0.21)
smile.bezierCurveTo(-0.13, -0.21, -0.24, -0.13, -0.25, 0)

const tongue = new Shape()
tongue.moveTo(-0.12, -0.16)
tongue.quadraticCurveTo(0, -0.065, 0.12, -0.16)
tongue.quadraticCurveTo(0, -0.23, -0.12, -0.16)

function statusColor(state) {
  if (state === 'listening') return '#5B9BD5'
  if (state === 'thinking') return '#4472C4'
  if (state === 'speaking') return '#161A3E'
  if (state === 'error') return '#C0392B'
  return '#D6E4F0'
}

export default function ProceduralAvatar({ state, amplitude }) {
  const headRef = useRef()
  const mouthRef = useRef()
  const ringRef = useRef()

  useFrame((clockState) => {
    const time = clockState.clock.getElapsedTime()
    if (headRef.current) {
      headRef.current.rotation.y = Math.sin(time * 0.7) * 0.08
      headRef.current.position.y = Math.sin(time * 1.2) * 0.025
    }

    if (mouthRef.current) {
      const volume = state === 'speaking' ? amplitude : 0
      const targetHeight = 0.22 + volume
      const scale = mouthRef.current.scale
      scale.y += (targetHeight - scale.y) * 0.45
    }

    if (ringRef.current) {
      ringRef.current.rotation.z = time * 0.8
      ringRef.current.scale.setScalar(state === 'thinking' ? 1 + Math.sin(time * 5) * 0.06 : 1)
      ringRef.current.visible = state === 'thinking'
    }
  })

  return (
    <group ref={headRef} position={[0, 0, 0]}>
      <mesh position={[0, 0, 0]}>
        <sphereGeometry args={[1, 64, 64]} />
        <meshStandardMaterial color="#D6E4F0" roughness={0.55} metalness={0.05} />
      </mesh>

      <mesh position={[-0.34, 0.24, 0.86]}>
        <sphereGeometry args={[0.09, 24, 24]} />
        <meshStandardMaterial color="#161A3E" />
      </mesh>

      <mesh position={[0.34, 0.24, 0.86]}>
        <sphereGeometry args={[0.09, 24, 24]} />
        <meshStandardMaterial color="#161A3E" />
      </mesh>

      {/* The head has radius 1. Keep the whole smile in front of it. */}
      <group ref={mouthRef} position={[0, -0.20, 1.005]} scale={[1, 0.22, 1]}>
        <mesh>
          <shapeGeometry args={[smile]} />
          <meshBasicMaterial color="#251B38" />
        </mesh>
        <mesh position={[0, 0, 0.002]} visible={state === 'speaking' && amplitude > 0.12}>
          <shapeGeometry args={[tongue]} />
          <meshBasicMaterial color="#F77E91" />
        </mesh>
      </group>

      <mesh position={[0, -1.16, 0]}>
        <cylinderGeometry args={[0.72, 0.95, 0.95, 48]} />
        <meshStandardMaterial color={statusColor(state)} roughness={0.6} />
      </mesh>

      <mesh ref={ringRef} position={[0, 0.03, 1.04]}>
        <torusGeometry args={[1.13, 0.018, 16, 96]} />
        <meshStandardMaterial color="#4472C4" emissive="#4472C4" emissiveIntensity={0.4} />
      </mesh>
    </group>
  )
}
