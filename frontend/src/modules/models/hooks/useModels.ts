import { useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'

import { useToast } from '@/shared/ui/toastContext'

import { fetchModels, saveModel } from '../api/modelsApi'
import type { ModelChoice } from '../types'

const MODELS_KEY = ['models']

/** The models, and the one that answers. */
export function useModels() {
  const { data } = useQuery({
    queryKey: MODELS_KEY,
    queryFn: ({ signal }) => fetchModels(signal),
  })
  return { models: data?.models, selected: data?.models.find(({ id }) => id === data.selected) }
}

/** The ID of the chosen model, or undefined while it is not known. */
export function getSelectedModel(queryClient: QueryClient) {
  return queryClient.getQueryData<ModelChoice>(MODELS_KEY)?.selected
}

/** Choose the model for the next questions. The page shows it at once and saves it meanwhile. */
export function useSelectModel() {
  const queryClient = useQueryClient()
  const showToast = useToast()
  return useMutation({
    mutationFn: saveModel,
    scope: { id: 'model' }, // one after the other, so the last choice is the one that stays
    onMutate: async (id) => {
      // A list that is still loading would bring the old choice back
      await queryClient.cancelQueries({ queryKey: MODELS_KEY })
      queryClient.setQueryData<ModelChoice>(
        MODELS_KEY,
        (choice) => choice && { ...choice, selected: id },
      )
    },
    onError: (error) => {
      showToast(`The model wasn’t saved. ${error.message}`, 'danger')
      void queryClient.invalidateQueries({ queryKey: MODELS_KEY })
    },
  })
}
