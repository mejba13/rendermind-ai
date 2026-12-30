const LINE = /^\d+\.\s+\*\*(.+?)\*\*\s+[—–-]\s+(.+)$/;
const CHAPTER = /^##\s+Chapter\s+\d+:\s*(.+)$/;

export interface Lesson {
  file: File;
  terms: string[];
  chapters: number;
}

/** A quick look before the upload. The server reads the file again and has the last word. */
export function look(file: File, text: string): Lesson {
  const lines = text.split(/\r?\n/);
  return { file, terms: lines.flatMap((l) => LINE.exec(l)?.[1] ?? []), chapters: lines.filter((l) => CHAPTER.test(l)).length };
}

export interface Group {
  title: string;
  terms: { name: string; definition: string }[];
}

export function outline(text: string): Group[] {
  const groups: Group[] = [];
  for (const line of text.split(/\r?\n/)) {
    const chapter = CHAPTER.exec(line);
    const term = LINE.exec(line);
    if (chapter) groups.push({ title: chapter[1], terms: [] });
    if (!term) continue;
    if (groups.length === 0) groups.push({ title: "", terms: [] });
    groups[groups.length - 1].terms.push({ name: term[1], definition: term[2] });
  }
  return groups.filter((g) => g.terms.length > 0);
}
