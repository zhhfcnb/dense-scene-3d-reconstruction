import { test } from 'node:test'
import assert from 'node:assert/strict'
import { createCameraLink, referenceFrame, cameraPreset } from '../src/components/cameraLink.ts'

test('camera changes reach the peer without echoing back to the source', () => {
  const link = createCameraLink()
  const left = Symbol(), right = Symbol()
  let leftCalls = 0, rightPose
  link.subscribe(left, () => leftCalls++)
  link.subscribe(right, (pose) => { rightPose = pose })
  const pose = { position: [2, 3, 4], target: [1, 0, 1], up: [0, 1, 0] }
  link.publish(pose, left)
  assert.equal(leftCalls, 0)
  assert.deepEqual(rightPose, pose)
})

test('late loading viewers receive the latest pose and can unsubscribe cleanly', () => {
  const link = createCameraLink()
  const pose = cameraPreset(3, 'top')
  link.publish(pose)
  let calls = 0
  const off = link.subscribe(Symbol(), (received) => { calls++; assert.deepEqual(received, pose) })
  assert.equal(calls, 1)
  off()
  link.publish(cameraPreset(3))
  assert.equal(calls, 1)
})

test('one subscriber cannot mutate the cached pose or another subscriber pose', () => {
  const link = createCameraLink()
  link.subscribe(Symbol(), (pose) => { pose.position[0] = 999 })
  let observed
  link.subscribe(Symbol(), (pose) => { observed = pose })
  const pose = cameraPreset(2)
  link.publish(pose)
  assert.deepEqual(observed, pose)
  assert.deepEqual(link.current, pose)
  const cached = link.current
  cached.target[0] = 42
  assert.equal(link.current.target[0], 0)
})

test('comparison shares a world center and extent, including off-origin scenes', () => {
  const frame = referenceFrame([10, -2, 4], [16, 6, 4])
  assert.deepEqual(frame.center, [13, 2, 4])
  assert.equal(frame.radius, 5)
  assert.deepEqual(cameraPreset(frame.radius, 'front').position, [0, 0, 12.5])
  assert.equal(referenceFrame([2, 0, 0], [1, 1, 1]), undefined)
  assert.equal(referenceFrame([NaN, 0, 0], [1, 1, 1]), undefined)
  assert.equal(referenceFrame(), undefined)
})
