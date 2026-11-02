import { describe, expect, it, vi } from 'vitest'
import { createLatestRunner } from './latestRunner.js'

// A task whose calls stay unfinished until the test finishes them, in any order.
function controllableTask() {
  const calls = []
  const task = vi.fn(
    (value) =>
      new Promise((resolve, reject) => {
        calls.push({ value, resolve, reject })
      }),
  )
  return { task, calls }
}

const flush = () => new Promise((resolve) => setTimeout(resolve))

describe('createLatestRunner', () => {
  it('runs only one task at a time', async () => {
    const { task } = controllableTask()
    const runner = createLatestRunner(task, { onResult() {}, onError() {} })

    runner.request('a')
    runner.request('b')
    await flush()

    expect(task).toHaveBeenCalledTimes(1)
    expect(task).toHaveBeenCalledWith('a')
  })

  it('after a task ends runs only the newest waiting value', async () => {
    const { task, calls } = controllableTask()
    const runner = createLatestRunner(task, { onResult() {}, onError() {} })

    runner.request('a')
    runner.request('b')
    runner.request('c')
    calls[0].resolve('done a')
    await flush()

    expect(task).toHaveBeenCalledTimes(2)
    expect(task).toHaveBeenLastCalledWith('c')
  })

  it('reports only the result of the newest value', async () => {
    const { task, calls } = controllableTask()
    const onResult = vi.fn()
    const runner = createLatestRunner(task, { onResult, onError() {} })

    runner.request('a')
    runner.request('b')
    calls[0].resolve('done a')
    await flush()
    calls[1].resolve('done b')
    await flush()

    expect(onResult).toHaveBeenCalledTimes(1)
    expect(onResult).toHaveBeenCalledWith('done b')
  })

  it('reports an error and keeps working', async () => {
    const { task, calls } = controllableTask()
    const onResult = vi.fn()
    const onError = vi.fn()
    const runner = createLatestRunner(task, { onResult, onError })

    runner.request('bad')
    calls[0].reject(new Error('invalid'))
    await flush()
    runner.request('good')
    calls[1].resolve('done')
    await flush()

    expect(onError).toHaveBeenCalledTimes(1)
    expect(onResult).toHaveBeenCalledWith('done')
  })

  it('cancel waits for the running task, drops its result and the waiting value', async () => {
    const { task, calls } = controllableTask()
    const onResult = vi.fn()
    const runner = createLatestRunner(task, { onResult, onError() {} })

    runner.request('a')
    runner.request('b')
    let cancelled = false
    const cancelling = runner.cancel().then(() => {
      cancelled = true
    })
    await flush()
    expect(cancelled).toBe(false) // the backend is still working on "a"

    calls[0].resolve('done a')
    await cancelling

    expect(onResult).not.toHaveBeenCalled()
    expect(task).toHaveBeenCalledTimes(1)
  })

  it('cancel with nothing running ends at once', async () => {
    const { task } = controllableTask()
    const runner = createLatestRunner(task, { onResult() {}, onError() {} })

    await runner.cancel()

    expect(task).not.toHaveBeenCalled()
  })
})
