import { describe, expect, it } from 'vitest'
import { useForge } from './store'

describe('mobileView', () => {
  it('defaults to build', () => {
    expect(useForge.getState().mobileView).toBe('build')
  })

  it('opens the log drawer on log and closes it when leaving', () => {
    useForge.getState().setMobileView('log')
    expect(useForge.getState().mobileView).toBe('log')
    expect(useForge.getState().logOpen).toBe(true)
    useForge.getState().setMobileView('3d')
    expect(useForge.getState().mobileView).toBe('3d')
    expect(useForge.getState().logOpen).toBe(false)
  })
})
