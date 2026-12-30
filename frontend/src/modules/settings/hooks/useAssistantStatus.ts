import { useQuery } from '@tanstack/react-query'

import { useModels } from '@/modules/models'

import { fetchAssistantStatus } from '../api/settingsApi'

export function useAssistantStatus() {
  const { selected } = useModels()
  return useQuery({
    // Each model has its own status
    queryKey: ['assistant-status', selected?.id],
    queryFn: ({ signal }) => fetchAssistantStatus(signal),
    retry: false,
  })
}
