import type { components } from '@/shared/api/schema'

export type Model = components['schemas']['ModelOut']
/** The models that can be used, and the ID of the one that answers this user. */
export type ModelChoice = components['schemas']['ModelChoiceOut']
