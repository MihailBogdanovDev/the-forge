// Per-frame animated poses shared by parts, wires, labels and the enclosure (one canvas, so a module singleton).
import { MathUtils } from 'three'
import type { GuideStep, Scene, Vec3 } from '../types'
import { LID_ID, benchPose, isAssemblyScene, lidPoseAtT, localT, makeAssemblyCtx, partPoseAtT, stepTargets } from './assembly'
import type { AssemblyCtx, Pose } from './assembly'
import { assemblyCenter, explodedPosition } from './explode'

const DEG = Math.PI / 180

export class AnimState {
  poses = new Map<string, Pose>()
  /** lid offset from its closed position (scene units) */
  lid: Vec3 = [0, 0, 0]
  /** explode amount 0..1: the slider, or in step view the mean progress; v1 scenes: the damped factor */
  s = 0
  assembly = false
  private local = new Map<string, number>()
  private v1 = 0
  private key: Scene | null = null
  private ctx: AssemblyCtx | null = null
  private center: Vec3 = [0, 0, 0]

  pose(id: string): Pose | undefined {
    return this.poses.get(id)
  }

  private reset(scene: Scene | null) {
    this.key = scene
    this.poses.clear()
    this.local.clear()
    this.v1 = 0
    this.lid = [0, 0, 0]
    this.assembly = isAssemblyScene(scene)
    this.ctx = scene && this.assembly ? makeAssemblyCtx(scene) : null
    this.center = assemblyCenter(scene?.parts ?? [])
  }

  /**
   * Advance one frame. `slider` is the target explode value, `steps` (when in step view) the guide steps and `stepView` its number.
   * Rotations are radians.
   */
  update(scene: Scene | null | undefined, slider: number, steps: GuideStep[] | null, stepView: number | null, dt: number) {
    const sc = scene ?? null
    if (sc !== this.key) this.reset(sc)
    if (!sc) return
    const parts = sc.parts ?? []
    const set = (id: string, position: Vec3, rotation: Vec3) => {
      const cur = this.poses.get(id)
      if (cur) {
        cur.position = position
        cur.rotation = rotation
      } else this.poses.set(id, { position, rotation })
    }

    if (!this.assembly || !this.ctx) {
      // v1: radial explode
      this.v1 = MathUtils.damp(this.v1, slider, 5, dt)
      this.s = this.v1
      for (const p of parts) set(p.id, explodedPosition(p, this.center, this.v1), [(p.rotation_deg?.[0] ?? 0) * DEG, (p.rotation_deg?.[1] ?? 0) * DEG, (p.rotation_deg?.[2] ?? 0) * DEG])
      return
    }

    const ctx = this.ctx
    const targets = stepView != null && steps ? stepTargets(parts, steps, stepView) : null
    const target = (id: string) => (targets ? (targets[id] ?? 0) : localT(slider, ctx.windows.get(id)))
    const follow = (id: string) => {
      const t = target(id)
      const cur = this.local.get(id)
      const next = cur === undefined ? t : Math.abs(cur - t) < 1e-4 ? t : MathUtils.damp(cur, t, targets ? 4.5 : 9, dt)
      this.local.set(id, next)
      return next
    }
    this.lid = lidPoseAtT(follow(LID_ID), ctx)
    let sum = 0
    let n = 0
    for (const p of parts) {
      if (p.is_context || !p.assembled_position_mm) {
        const b = benchPose(p)
        set(p.id, b.position, b.rotation)
        continue
      }
      const t = follow(p.id)
      sum += t
      n++
      const pose = partPoseAtT(p, t, ctx, this.lid)
      set(p.id, pose.position, pose.rotation)
    }
    this.s = targets ? (n ? sum / n : 0) : slider
  }
}

export const anim = new AnimState()
