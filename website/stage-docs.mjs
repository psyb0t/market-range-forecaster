// Copy docs/*.md into the Docusaurus content directory, order the sidebar by each page's nav_order, and copy
// llms.txt to the site root.
import { copyFileSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { resolve } from "node:path";

const source = "../docs";
const guides = [];
for (const directory of [".content", ".assets"]) {
  rmSync(directory, { recursive: true, force: true });
  mkdirSync(directory);
}

for (const filename of readdirSync(source)) {
  if (!filename.endsWith(".md")) continue;
  const id = filename.slice(0, -3);
  let page = readFileSync(resolve(source, filename), "utf8");
  if (id === "index" && !/^slug:\s*\/\s*$/m.test(page)) {
    page = page.replace(/^---\r?\n/, "---\nslug: /\n");
  }
  const order = Number(page.match(/^nav_order:\s*(\d+)$/m)?.[1] ?? Infinity);
  guides.push({ id, order });
  writeFileSync(resolve(".content", filename), page);
}

guides.sort((a, b) => (a.order !== b.order ? a.order - b.order : a.id.localeCompare(b.id)));
writeFileSync("guide-order.mjs", "export const guides = " + JSON.stringify(guides.map(({ id }) => id)) + ";\n");
copyFileSync(resolve(source, "llms.txt"), ".assets/llms.txt");
