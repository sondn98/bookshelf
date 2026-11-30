// Class-based alignment for paragraphs, headings and table cells (LLD §9.4).
// Renders class="align-*" (never style=), so it works under the strict CSP
// and survives the server-side allow-list.
import { Extension } from "@tiptap/core";

const VALUES = ["left", "center", "right"];

export const CellAlign = Extension.create({
  name: "cellAlign",

  addGlobalAttributes() {
    return [
      {
        types: ["paragraph", "heading", "tableCell", "tableHeader"],
        attributes: {
          align: {
            default: null,
            parseHTML: (element) => {
              const match = VALUES.find((v) => element.classList.contains(`align-${v}`));
              return match || null;
            },
            renderHTML: (attributes) => (attributes.align ? { class: `align-${attributes.align}` } : {}),
          },
        },
      },
    ];
  },

  addCommands() {
    return {
      setAlign:
        (value) =>
        ({ commands }) => {
          const align = VALUES.includes(value) && value !== "left" ? value : null;
          return ["paragraph", "heading", "tableCell", "tableHeader"]
            .map((type) => commands.updateAttributes(type, { align }))
            .some(Boolean);
        },
    };
  },
});
