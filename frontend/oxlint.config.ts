import { defineConfig } from 'oxlint'

/*
 * Import rules: app -> modules -> shared
 *
 * - Inside a module, import with a relative path ('../hooks/useNotes').
 * - Everything else is imported with '@/', and modules only through their index.ts.
 */

// Which other modules a module may use. Keep this free of circles.
const MODULE_USES: Record<string, string[]> = {
  auth: [],
  landing: [],
  tasks: ['auth'],
  notes: ['auth'],
  documents: ['auth'],
  models: [],
  settings: ['auth', 'models'],
  chat: ['auth', 'tasks', 'documents', 'models'],
}

const insideModule = {
  regex: '^@/modules/[^/]+/',
  message: "Import a module only through its index.ts: '@/modules/<name>'.",
}
const farRelative = {
  // '../../...', and '../notes' from a file directly in another module's folder
  regex: `^\\.\\./(\\.\\./|(${Object.keys(MODULE_USES).join('|')})(/|$))`,
  message: "Use '@/...' to import from another part of the app.",
}
const appLayer = {
  regex: '^@/app(/|$)|^\\.\\./app(/|$)',
  message: 'modules/ and shared/ must not import from app/.',
}
const anyModule = {
  regex: '^@/modules(/|$)|^\\.\\./modules(/|$)',
  message: 'shared/ must not import from modules/.',
}

type Pattern = { regex: string; message: string } | { group: string[]; message: string }

function restrictImports(...patterns: Pattern[]) {
  return { 'no-restricted-imports': ['error', { patterns }] as ['error', object] }
}

export default defineConfig({
  plugins: ['react', 'typescript', 'oxc', 'import', 'jsx-a11y', 'vitest'],
  ignorePatterns: ['dist', 'src/shared/api/schema.d.ts'],
  rules: {
    'react/rules-of-hooks': 'error',
    'react/exhaustive-deps': 'error',
    'react/only-export-components': ['warn', { allowConstantExport: true }],
    'import/no-cycle': 'error',
    // Would replace role="status" with <output>, which is meant for form results
    'jsx-a11y/prefer-tag-over-role': 'off',
    'vitest/require-mock-type-parameters': 'off',
  },
  overrides: [
    { files: ['src/app/**'], rules: restrictImports(insideModule, farRelative) },
    { files: ['src/shared/**'], rules: restrictImports(anyModule, appLayer, farRelative) },
    // A new module must be added to MODULE_USES before it may use another module
    {
      files: ['src/modules/**'],
      rules: restrictImports(anyModuleExcept([]), appLayer, farRelative),
    },
    ...Object.entries(MODULE_USES).map(([name, uses]) => ({
      files: [`src/modules/${name}/**`],
      rules: restrictImports(insideModule, anyModuleExcept(uses), appLayer, farRelative),
    })),
  ],
})

function anyModuleExcept(allowed: string[]) {
  return {
    group: ['@/modules/*', ...allowed.map((name) => `!@/modules/${name}`)],
    message: `This module may use: ${allowed.join(', ') || 'no other module'} (see oxlint.config.ts).`,
  }
}
