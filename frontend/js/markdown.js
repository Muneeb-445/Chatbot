import { escapeHtml } from "./dom.js";

export function renderSafeMarkdown(rawText) {
  let source = String(rawText || "")
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/?(p|div)>/gi, "\n")
    .replace(/<h1[^>]*>([\s\S]*?)<\/h1>/gi, "\n# $1\n")
    .replace(/<h2[^>]*>([\s\S]*?)<\/h2>/gi, "\n## $1\n")
    .replace(/<h3[^>]*>([\s\S]*?)<\/h3>/gi, "\n### $1\n");

  const escaped = escapeHtml(source);
  const codeBlocks = [];
  let text = escaped.replace(/```([\s\S]*?)```/g, (_m, code) => {
    const idx = codeBlocks.length;
    codeBlocks.push(`<pre><code>${code.trim()}</code></pre>`);
    return `@@CODEBLOCK_${idx}@@`;
  });

  text = text.replace(/`([^`\n]+)`/g, "<code>$1</code>");
  text = text.replace(/\*\*([^*\n]+)\*\*/g, "<strong>$1</strong>");
  text = text.replace(/\*([^*\n]+)\*/g, "<em>$1</em>");
  text = text.replace(/\[([^\]\n]+)\]\((https?:\/\/[^)\s]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');

  const lines = text.split("\n");
  const htmlParts = [];
  let inList = false;
  let listType = "";
  let inBlockquote = false;

  const closeList = () => {
    if (inList) {
      htmlParts.push(`</${listType}>`);
      inList = false;
      listType = "";
    }
  };
  const closeBlockquote = () => {
    if (inBlockquote) {
      htmlParts.push("</blockquote>");
      inBlockquote = false;
    }
  };

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    const trimmed = line.trim();
    if (!trimmed) {
      closeList();
      closeBlockquote();
      continue;
    }

    if (trimmed.startsWith("@@CODEBLOCK_")) {
      closeList();
      closeBlockquote();
      htmlParts.push(trimmed);
      continue;
    }

    const tableSeparator = (lines[i + 1] || "").trim();
    const isTableSeparator = /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?\s*$/.test(tableSeparator);
    if (trimmed.includes("|") && isTableSeparator) {
      closeList();
      closeBlockquote();

      const splitTableRow = (row) => row
        .trim()
        .replace(/^\|/, "")
        .replace(/\|$/, "")
        .split("|")
        .map((cell) => cell.trim());

      const headers = splitTableRow(trimmed);
      htmlParts.push("<table><thead><tr>");
      headers.forEach((header) => htmlParts.push(`<th>${header}</th>`));
      htmlParts.push("</tr></thead><tbody>");

      i += 2;
      while (i < lines.length) {
        const row = lines[i].trim();
        if (!row.includes("|")) break;
        const cells = splitTableRow(row);
        htmlParts.push("<tr>");
        headers.forEach((_header, idx) => htmlParts.push(`<td>${cells[idx] || ""}</td>`));
        htmlParts.push("</tr>");
        i++;
      }
      i--;
      htmlParts.push("</tbody></table>");
      continue;
    }

    const headingMatch = trimmed.match(/^(#{1,3})\s+(.+)$/);
    if (headingMatch) {
      closeList();
      closeBlockquote();
      const level = headingMatch[1].length;
      htmlParts.push(`<h${level}>${headingMatch[2]}</h${level}>`);
      continue;
    }

    if (/^([-*_])\s*\1\s*\1+$/.test(trimmed)) {
      closeList();
      closeBlockquote();
      htmlParts.push("<hr>");
      continue;
    }

    const bulletMatch = trimmed.match(/^[-+*]\s+(.+)$/);
    if (bulletMatch) {
      closeBlockquote();
      if (!inList || listType !== "ul") {
        closeList();
        htmlParts.push("<ul>");
        inList = true;
        listType = "ul";
      }
      htmlParts.push(`<li>${bulletMatch[1]}</li>`);
      continue;
    }

    const orderedMatch = trimmed.match(/^(\d+)[.)]\s+(.+)$/);
    if (orderedMatch) {
      closeBlockquote();
      if (!inList || listType !== "ol") {
        closeList();
        htmlParts.push("<ol>");
        inList = true;
        listType = "ol";
      }
      htmlParts.push(`<li>${orderedMatch[2]}</li>`);
      continue;
    }

    if (trimmed.startsWith("&gt; ") || trimmed.startsWith("> ")) {
      closeList();
      if (!inBlockquote) {
        htmlParts.push("<blockquote>");
        inBlockquote = true;
      }
      htmlParts.push(`<p>${trimmed.replace(/^(&gt;|>)\s*/, "")}</p>`);
      continue;
    }

    closeList();
    closeBlockquote();
    htmlParts.push(`<p>${trimmed}</p>`);
  }
  closeList();
  closeBlockquote();

  let finalHtml = htmlParts.join("");
  codeBlocks.forEach((block, idx) => {
    finalHtml = finalHtml.replace(`@@CODEBLOCK_${idx}@@`, block);
  });
  return finalHtml || "<p></p>";
}
