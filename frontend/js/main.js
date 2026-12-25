import { getToken, setUnauthorizedHandler } from "./api.js";
import { handleUnauthorized, initAuth, restoreSession } from "./auth.js";
import { initChat } from "./chat.js";
import { initConversations } from "./conversations.js";
import { initDocuments } from "./documents.js";
import { initNavigation } from "./navigation.js";
import { initNotes } from "./notes.js";
import { initSettings } from "./settings.js";
import { initTasks } from "./tasks.js";

async function bootstrap() {
  setUnauthorizedHandler(handleUnauthorized);
  initSettings();
  initAuth();
  initNavigation();
  initConversations();
  initChat();
  initNotes();
  initDocuments();
  initTasks();
  if (getToken()) await restoreSession();
}

document.addEventListener("DOMContentLoaded", bootstrap);
