import { describe, expect, it } from 'vitest'
import { PART_MODELS } from '../../types'
import { MODEL_COMPONENTS, modelFor } from './index'

describe('part model registry', () => {
  it('has a component for every PartModel key', () => {
    for (const key of PART_MODELS) expect(typeof MODEL_COMPONENTS[key], key).toBe('function')
  })
  it('falls back by shape for unknown or missing keys', () => {
    expect(modelFor('nope_9000', 'cylinder')).toBe(MODEL_COMPONENTS.generic_cylinder)
    expect(modelFor(undefined, 'board')).toBe(MODEL_COMPONENTS.generic_board)
    expect(modelFor(undefined, 'box')).toBe(MODEL_COMPONENTS.generic_box)
    expect(modelFor('esp32_devkit', 'box')).toBe(MODEL_COMPONENTS.esp32_devkit)
  })
})
