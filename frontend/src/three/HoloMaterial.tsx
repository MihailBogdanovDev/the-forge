import { useEffect, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import { shaderMaterial } from '@react-three/drei'
import { AdditiveBlending, Color, DoubleSide } from 'three'
import type { ColorHint } from '../types'
import { fragment, vertex } from './holoShader'

export const HINT_COLORS: Record<ColorHint, string> = {
  cyan: '#3fd8ff',
  amber: '#ffb347',
  green: '#5dffa8',
  red: '#ff5d6c',
  violet: '#b18cff',
}

export const HoloMaterialImpl = shaderMaterial(
  { uColor: new Color('#3fd8ff'), uTime: 0, uHighlight: 0, uAlpha: 0.2, uDim: 0 },
  vertex,
  fragment,
)

/** Creates a hologram material instance and keeps its clock running. */
export function useHoloMaterial(color: string, alpha = 0.2) {
  const mat = useMemo(() => {
    const m = new HoloMaterialImpl()
    m.transparent = true
    m.depthWrite = false
    m.side = DoubleSide
    m.blending = AdditiveBlending
    m.toneMapped = false
    return m
  }, [])
  useEffect(() => {
    mat.uColor.set(color)
    mat.uAlpha = alpha
  }, [mat, color, alpha])
  useEffect(() => () => mat.dispose(), [mat])
  useFrame(({ clock }) => {
    mat.uTime = clock.elapsedTime
  })
  return mat
}
