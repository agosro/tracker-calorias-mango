import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../../shared/api/client.ts'
import { getDay, type Day } from '../../shared/api/diary.ts'

export function useDay(date: string) {
  const [day, setDay] = useState<Day | null>(null)
  const [error, setError] = useState<string | null>(null)

  const reload = useCallback(() => {
    getDay(date)
      .then((loaded) => {
        setDay(loaded)
        setError(null)
      })
      .catch((problem: unknown) => {
        setError(problem instanceof ApiError ? problem.message : 'No pude leer tu día.')
      })
  }, [date])

  useEffect(reload, [reload])

  return { day, error, setDay, reload }
}
