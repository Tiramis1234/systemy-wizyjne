// Runs an async task one call at a time and keeps only the newest waiting value.
//
// Needed because the backend stores the result of every request: with two requests
// in progress the older one could finish last and overwrite the newer result.
export function createLatestRunner(task, { onResult, onError }) {
  let running = null // promise of the loop below; null = nothing in progress
  let waiting = null // { value } of the newest request not started yet
  let cancelled = false

  // The answer matters only if nothing newer was asked for in the meantime.
  const isCurrent = () => !waiting && !cancelled

  async function runWaitingValues() {
    while (waiting) {
      const { value } = waiting
      waiting = null
      cancelled = false
      try {
        const result = await task(value)
        if (isCurrent()) onResult(result)
      } catch (error) {
        if (isCurrent()) onError(error)
      }
    }
    running = null
  }

  return {
    request(value) {
      waiting = { value }
      if (!running) running = runWaitingValues()
    },
    // Drops what is waiting and resolves when the backend has finished what it started,
    // so a reset or a new image cannot be overwritten by a late result.
    async cancel() {
      waiting = null
      cancelled = true
      await running
    },
  }
}
