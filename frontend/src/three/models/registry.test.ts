import { describe, expect, it } from 'vitest'
import { PART_MODELS } from '../../types'
import { MATERIAL_MODELS, MODEL_COMPONENTS, modelFor, refineModelKey } from './index'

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
  it('has a component for every material model', () => {
    for (const key of Object.keys(MATERIAL_MODELS)) expect(typeof MATERIAL_MODELS[key], key).toBe('function')
    expect(modelFor('sheet_clear', 'board')).toBe(MATERIAL_MODELS.sheet_clear)
  })
  it('refines catch-all keys from the label only', () => {
    expect(refineModelKey('generic_board', 'board', 'Clear window')).toBe('sheet_clear')
    expect(refineModelKey('generic_board', 'board', 'Foam pad')).toBe('foam_pad')
    expect(refineModelKey('generic_box', 'box', 'Kapton tape')).toBe('tape_roll')
    expect(refineModelKey('generic_cylinder', 'cylinder', 'M2 screws')).toBe('screw_set')
    expect(refineModelKey('generic_box', 'box', 'Cardboard spacer')).toBe('plain_panel')
    expect(refineModelKey('generic_board', 'board', 'Unknown sensor board')).toBe('generic_board')
    expect(refineModelKey('esp32_devkit', 'board', 'acrylic window')).toBe('esp32_devkit')
    expect(refineModelKey('generic_box', 'box', 'Membrane keypad')).toBe('generic_box')
    expect(refineModelKey('generic_box', 'box', 'Touchpad')).toBe('generic_box')
  })
})
