import { inDays } from './days'

/** What the assistant shows for one step. */
export type StepResult =
  | { kind: 'plan'; rows: string[] }
  | { kind: 'search'; items: { title: string; tag: string }[] }
  | { kind: 'read'; file: string; pages: string; lines: [string, string] }
  | { kind: 'tasks'; rows: { title: string; date: string }[] }
  | { kind: 'note'; title: string; lines: string[] }
  | { kind: 'reply'; text: string }

export type Step = {
  title: string
  /** Shown when the step is finished. */
  summary: string
  /** The part of the app where it happens. */
  place: 'Plan' | 'Documents' | 'Notes' | 'Memories' | 'Tasks' | 'Chat'
  /** Joins the results at the bottom, such as "3 tasks". */
  made?: string
  result: StepResult
}

export type Goal = { title: string; steps: Step[] }

const MANUAL = 'Company_Policy_Manual.pdf'

export const GOALS: Goal[] = [
  {
    title: 'Plan our refund review',
    steps: [
      {
        title: 'Break the job down',
        summary: 'Four things to do',
        place: 'Plan',
        result: {
          kind: 'plan',
          rows: [
            'Find the right document',
            'Read what it says on refunds',
            'Turn it into tasks',
            'Note what’s unclear',
          ],
        },
      },
      {
        title: 'Search your documents',
        summary: 'Two PDFs, one that fits',
        place: 'Documents',
        result: {
          kind: 'search',
          items: [
            { title: MANUAL, tag: 'Best match' },
            { title: 'sample-return-refund-policy-template.pdf', tag: 'Related' },
          ],
        },
      },
      {
        title: 'Read the pages that matter',
        summary: 'Four pages out of eight',
        place: 'Documents',
        made: '4 pages read',
        result: {
          kind: 'read',
          file: MANUAL,
          pages: 'p. 2, 4, 5, 8',
          lines: ['Returns without a receipt need approval.', 'Refunds go back to the original card.'],
        },
      },
      {
        title: 'Create the tasks',
        summary: 'Three, with dates',
        place: 'Tasks',
        made: '3 tasks',
        result: {
          kind: 'tasks',
          rows: [
            { title: 'Agree who approves refunds', date: inDays(0) },
            { title: 'Check the wording on page 5', date: inDays(4) },
            { title: 'Share the final version', date: inDays(8) },
          ],
        },
      },
      {
        title: 'Write down what’s unclear',
        summary: 'One note, two questions',
        place: 'Notes',
        made: '1 note',
        result: {
          kind: 'note',
          title: 'Refund policy questions',
          lines: ['Who approves when a manager is away?', 'Is there a time limit for returns?'],
        },
      },
      {
        title: 'Report back',
        summary: 'Everything in one message',
        place: 'Chat',
        result: {
          kind: 'reply',
          text: 'Your review is planned. Three tasks are on your list, and I noted two questions the manual doesn’t answer.',
        },
      },
    ],
  },
  {
    title: 'Get me ready for the policy meeting',
    steps: [
      {
        title: 'Break the job down',
        summary: 'Four things to do',
        place: 'Plan',
        result: {
          kind: 'plan',
          rows: [
            'Find what you wrote before',
            'Check it against the manual',
            'Write a short briefing',
            'Add the meeting to your tasks',
          ],
        },
      },
      {
        title: 'Search your notes',
        summary: 'Three notes, one that fits',
        place: 'Notes',
        result: {
          kind: 'search',
          items: [
            { title: 'Refund policy questions', tag: 'Best match' },
            { title: 'Team meeting, follow-ups', tag: 'Related' },
            { title: 'Ideas for the handbook', tag: 'Related' },
          ],
        },
      },
      {
        title: 'Check the manual',
        summary: 'Two pages out of eight',
        place: 'Documents',
        made: '2 pages read',
        result: {
          kind: 'read',
          file: MANUAL,
          pages: 'p. 4, 5',
          lines: ['Items can be returned within 30 days.', 'A manager signs off exceptions.'],
        },
      },
      {
        title: 'Write the briefing',
        summary: 'One note, three points',
        place: 'Notes',
        made: '1 note',
        result: {
          kind: 'note',
          title: 'Briefing: refund policy',
          lines: [
            'Returns are open for 30 days.',
            'Exceptions need a manager.',
            'Still open: who decides when they are away?',
          ],
        },
      },
      {
        title: 'Add it to your tasks',
        summary: 'One task for tomorrow',
        place: 'Tasks',
        made: '1 task',
        result: {
          kind: 'tasks',
          rows: [{ title: 'Read the briefing before the meeting', date: inDays(1) }],
        },
      },
      {
        title: 'Report back',
        summary: 'Everything in one message',
        place: 'Chat',
        result: {
          kind: 'reply',
          text: 'You’re ready. The briefing is in your notes, and one question is still open: who decides when a manager is away.',
        },
      },
    ],
  },
  {
    title: 'Start my Python project',
    steps: [
      {
        title: 'Break the job down',
        summary: 'Three things to do',
        place: 'Plan',
        result: {
          kind: 'plan',
          rows: ['Recall how you like to work', 'Find your setup note', 'List the first tasks'],
        },
      },
      {
        title: 'Check your memories',
        summary: 'Two that help',
        place: 'Memories',
        result: {
          kind: 'search',
          items: [
            { title: 'My projects use Python 3.12', tag: 'Best match' },
            { title: 'I prefer short answers', tag: 'Related' },
          ],
        },
      },
      {
        title: 'Open your setup note',
        summary: 'Your own checklist',
        place: 'Notes',
        made: '1 note read',
        result: {
          kind: 'note',
          title: 'Python project setup',
          lines: ['Use 3.12 and pin versions.', 'Tests first, then the README.'],
        },
      },
      {
        title: 'Create the tasks',
        summary: 'Four, in the right order',
        place: 'Tasks',
        made: '4 tasks',
        result: {
          kind: 'tasks',
          rows: [
            { title: 'Set up virtual environment', date: inDays(0) },
            { title: 'Install required libraries', date: inDays(1) },
            { title: 'Write unit tests', date: inDays(3) },
            { title: 'Create documentation', date: inDays(6) },
          ],
        },
      },
      {
        title: 'Report back',
        summary: 'Everything in one message',
        place: 'Chat',
        result: {
          kind: 'reply',
          text: 'Your project has a plan. Four tasks, based on your own setup note and Python 3.12.',
        },
      },
    ],
  },
]
