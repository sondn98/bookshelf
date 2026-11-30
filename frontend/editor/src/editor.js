// Bookshelf admin editor (FR-20, LLD §9.4). Bundled by esbuild into
// blog/static/blog/editor/editor.js. The server sanitizes whatever this sends.
import { Editor } from "@tiptap/core";
import Image from "@tiptap/extension-image";
import { TableKit } from "@tiptap/extension-table";
import StarterKit from "@tiptap/starter-kit";
import { CellAlign } from "./cell-align.js";

const LANGUAGES = [
  ["", "Plain"], ["bash", "Bash"], ["css", "CSS"], ["go", "Go"], ["html", "HTML"], ["java", "Java"],
  ["javascript", "JavaScript"], ["json", "JSON"], ["python", "Python"], ["rust", "Rust"],
  ["sql", "SQL"], ["typescript", "TypeScript"], ["yaml", "YAML"],
];

const form = document.getElementById("post-form");
const shell = document.getElementById("editor");
const textarea = document.getElementById("id_body");

if (form && shell && textarea) {
  const toolbar = shell.querySelector(".editor-toolbar");
  const area = shell.querySelector(".editor-area");
  const uploadUrl = form.dataset.uploadUrl;
  const csrfToken = document.querySelector('meta[name="csrf-token"]').content;
  let dirty = false;

  const editor = new Editor({
    element: area,
    content: textarea.value,
    extensions: [
      StarterKit.configure({
        heading: { levels: [2, 3, 4] },
        underline: false,
        codeBlock: { languageClassPrefix: "language-" },
        link: { openOnClick: false, autolink: true, defaultProtocol: "https" },
      }),
      Image.configure({ inline: false, allowBase64: false }),
      TableKit.configure({ table: { resizable: false } }),
      CellAlign,
    ],
    editorProps: {
      attributes: { "aria-label": "Post body", role: "textbox", "aria-multiline": "true" },
      handlePaste: (_view, event) => insertImageFiles(event.clipboardData && event.clipboardData.files),
      handleDrop: (_view, event, _slice, moved) => !moved && insertImageFiles(event.dataTransfer && event.dataTransfer.files),
    },
    onUpdate: () => {
      dirty = true;
      refresh();
    },
    onSelectionUpdate: () => refresh(),
  });

  // --- Image upload + required alt text --------------------------------------
  const dialog = document.getElementById("alt-dialog");
  const altInput = document.getElementById("alt-text");
  const altDecorative = document.getElementById("alt-decorative");
  const altError = document.getElementById("alt-error");

  function askAltText() {
    return new Promise((resolve) => {
      altInput.value = "";
      altDecorative.checked = false;
      altError.hidden = true;
      const onClose = () => {
        dialog.removeEventListener("close", onClose);
        if (dialog.returnValue !== "ok") return resolve(null);
        resolve(altDecorative.checked ? "" : altInput.value.trim());
      };
      dialog.addEventListener("close", onClose);
      dialog.showModal();
      altInput.focus();
    });
  }

  dialog.querySelector('button[value="ok"]').addEventListener("click", (event) => {
    if (!altDecorative.checked && !altInput.value.trim()) {
      event.preventDefault();
      altError.hidden = false;
      altInput.focus();
    }
  });

  async function uploadImage(file) {
    const body = new FormData();
    body.append("file", file);
    const response = await fetch(uploadUrl, {
      method: "POST",
      body,
      credentials: "same-origin",
      headers: { "X-CSRFToken": csrfToken },
    });
    const data = await response.json().catch(() => ({ error: "Upload failed." }));
    if (!response.ok) throw new Error(data.error || "Upload failed.");
    return data;
  }

  async function insertImage(file) {
    const alt = await askAltText();
    if (alt === null) return;
    try {
      const data = await uploadImage(file);
      editor.chain().focus().setImage({ src: data.url, alt }).run();
    } catch (error) {
      window.alert(error.message);
    }
  }

  function insertImageFiles(files) {
    const images = Array.from(files || []).filter((f) => /^image\/(jpeg|png)$/.test(f.type));
    if (!images.length) return false;
    (async () => {
      for (const file of images) await insertImage(file);
    })();
    return true;
  }

  const filePicker = document.createElement("input");
  filePicker.type = "file";
  filePicker.accept = "image/jpeg,image/png";
  filePicker.hidden = true;
  filePicker.addEventListener("change", () => {
    if (filePicker.files[0]) insertImage(filePicker.files[0]);
    filePicker.value = "";
  });
  shell.appendChild(filePicker);

  // --- Toolbar ------------------------------------------------------------------
  const controls = [];

  // Visible text is the accessible name (WCAG 2.5.3 label-in-name).
  function button(label, run, isActive) {
    const el = document.createElement("button");
    el.type = "button";
    el.textContent = label;
    // Keep focus (and the selection) in the editor when clicking with a mouse.
    el.addEventListener("mousedown", (event) => event.preventDefault());
    el.addEventListener("click", () => run(editor.chain().focus()));
    toolbar.appendChild(el);
    controls.push(() => {
      if (isActive) el.setAttribute("aria-pressed", String(isActive()));
    });
    return el;
  }

  function select(title, options, onChange) {
    const el = document.createElement("select");
    el.title = title;
    el.setAttribute("aria-label", title);
    for (const [value, label] of options) el.add(new Option(label, value));
    el.addEventListener("change", () => onChange(el));
    toolbar.appendChild(el);
    return el;
  }

  button("Bold", (c) => c.toggleBold().run(), () => editor.isActive("bold"));
  button("Italic", (c) => c.toggleItalic().run(), () => editor.isActive("italic"));
  button("Strike", (c) => c.toggleStrike().run(), () => editor.isActive("strike"));
  button("Code", (c) => c.toggleCode().run(), () => editor.isActive("code"));
  for (const level of [2, 3, 4]) {
    button(`H${level}`, (c) => c.toggleHeading({ level }).run(), () => editor.isActive("heading", { level }));
  }
  button("Bullets", (c) => c.toggleBulletList().run(), () => editor.isActive("bulletList"));
  button("Numbers", (c) => c.toggleOrderedList().run(), () => editor.isActive("orderedList"));
  button("Quote", (c) => c.toggleBlockquote().run(), () => editor.isActive("blockquote"));
  button("Rule", (c) => c.setHorizontalRule().run());
  button("Link", (c) => {
    const previous = editor.getAttributes("link").href || "";
    const url = window.prompt("Link URL (leave empty to remove)", previous);
    if (url === null) return;
    if (url.trim() === "") c.extendMarkRange("link").unsetLink().run();
    else c.extendMarkRange("link").setLink({ href: url.trim() }).run();
  }, () => editor.isActive("link"));
  button("Code block", (c) => c.toggleCodeBlock({ language: languageSelect.value || null }).run(), () => editor.isActive("codeBlock"));
  const languageSelect = select("Code block language", LANGUAGES, (el) => {
    if (editor.isActive("codeBlock")) editor.chain().focus().updateAttributes("codeBlock", { language: el.value || null }).run();
  });
  select(
    "Table",
    [["", "Table…"], ["insert", "Insert table"], ["addRowAfter", "Add row"], ["addColumnAfter", "Add column"],
     ["deleteRow", "Delete row"], ["deleteColumn", "Delete column"], ["toggleHeaderRow", "Toggle header row"],
     ["deleteTable", "Delete table"]],
    (el) => {
      const action = el.value;
      el.value = "";
      const chain = editor.chain().focus();
      if (action === "insert") chain.insertTable({ rows: 3, cols: 3, withHeaderRow: true }).run();
      else if (action) chain[action]().run();
    },
  );
  select("Align", [["", "Align…"], ["left", "Left"], ["center", "Center"], ["right", "Right"]], (el) => {
    const value = el.value;
    el.value = "";
    if (value) editor.chain().focus().setAlign(value).run();
  });
  button("Image", () => filePicker.click());
  button("Undo", (c) => c.undo().run());
  button("Redo", (c) => c.redo().run());

  function refresh() {
    for (const update of controls) update();
    if (editor.isActive("codeBlock")) languageSelect.value = editor.getAttributes("codeBlock").language || "";
  }

  // --- Form integration ---------------------------------------------------------
  textarea.hidden = true;
  shell.hidden = false;
  refresh();

  for (const input of form.querySelectorAll("input, select, textarea")) {
    input.addEventListener("input", () => {
      dirty = true;
    });
  }
  form.addEventListener("submit", () => {
    textarea.value = editor.getHTML();
    dirty = false;
  });
  window.addEventListener("beforeunload", (event) => {
    if (!dirty) return;
    event.preventDefault();
    event.returnValue = "";
  });
}
