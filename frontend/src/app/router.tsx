import { Suspense } from 'react'
import { Outlet, type RouteObject } from 'react-router'

import { GuestOnly, LoginPage, RegisterPage, RequireAuth, VisitorsOnly } from '@/modules/auth'
import { ChatPage } from '@/modules/chat'
import { DocumentsPage } from '@/modules/documents'
import { LandingPage } from '@/modules/landing'
import { NotesPage } from '@/modules/notes'
import { SettingsPage } from '@/modules/settings'
import { TasksPage } from '@/modules/tasks'

import { AppLayout } from './layout/AppLayout'
import { ErrorPage } from './pages/ErrorPage'
import { NotFoundPage } from './pages/NotFoundPage'

/** All page addresses. */
export const routes: RouteObject[] = [
  {
    element: (
      <Suspense>
        <Outlet />
      </Suspense>
    ),
    errorElement: <ErrorPage />,
    children: [
      { element: <VisitorsOnly />, children: [{ index: true, element: <LandingPage /> }] },
      {
        element: <GuestOnly />,
        children: [
          { path: '/login', element: <LoginPage /> },
          { path: '/register', element: <RegisterPage /> },
        ],
      },
      {
        element: <RequireAuth />,
        children: [
          {
            element: <AppLayout />,
            children: [
              {
                // A crash of one page leaves the navigation usable
                errorElement: <ErrorPage />,
                children: [
                  { path: '/chat/:chatId?', element: <ChatPage /> },
                  { path: '/tasks', element: <TasksPage /> },
                  { path: '/notes/:noteId?', element: <NotesPage /> },
                  { path: '/documents', element: <DocumentsPage /> },
                  { path: '/settings', element: <SettingsPage /> },
                ],
              },
            ],
          },
        ],
      },
      // Every shared component on one page. The build removes this branch, and the page with it
      ...(import.meta.env.DEV
        ? [
            {
              path: '/dev/ui',
              lazy: async () => ({ Component: (await import('./dev/DevUi')).default }),
            },
          ]
        : []),
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]
