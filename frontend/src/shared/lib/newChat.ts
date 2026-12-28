/**
 * Sent along when another page opens /chat with a prepared question. It is part of the
 * navigation and not of the address, because it can contain private text.
 */
export type NewChatState = { question: string }
