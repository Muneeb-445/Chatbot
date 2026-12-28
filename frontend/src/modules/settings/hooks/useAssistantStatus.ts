import { useQuery } from '@tanstack/react-query'

import { fetchAssistantStatus } from '../api/settingsApi'

export function useAssistantStatus() {
  return useQuery({
    queryKey: ['assistant-status'],
    queryFn: ({ signal }) => fetchAssistantStatus(signal),
    retry: false,
  })
}
