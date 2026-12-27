"""Source-first extraction. Rules work offline, model output must cite the supplied text."""

import hashlib
import re
from types import SimpleNamespace

from pydantic import BaseModel, Field

from ..ai import provider
from ..schemas import Entry, Exercise

TYPES = {
    "单项选择": "choice",
    "单选": "choice",
    "多项选择": "multiple",
    "多选": "multiple",
    "判断": "boolean",
    "填空": "blank",
    "名词解释": "definition",
    "简答": "short",
    "论述": "essay",
    "问答": "short",
    "知识点": "knowledge",
    "概念定义": "knowledge",
    "概念": "knowledge",
    "定义": "knowledge",
    "选择": "choice",
    "其他内容": "other",
    "未分类": "other",
    "single choice": "choice",
    "multiple select": "multiple",
    "true/false": "boolean",
    "multiple choice": "choice",
    "short answer": "short",
    "essay": "essay",
    "definition": "definition",
    "fill in the blank": "blank",
}
TYPE = re.compile(
    r"^(?:[一二三四五六七八九十]+[、.．]\s*)?[【\[]?("
    + "|".join(TYPES)
    + r")(?:题|questions?)?[】\]]?\s*(?:[:：、.]\s*|(?=\s|$|\d)|(?<=[】\]]))",
    re.I,
)
NUMBER = re.compile(r"^(?:(?:题目|question|Q)\s*)?[(（]?(\d{1,4})[.．、:：)）]\s*", re.I)
OPTION = re.compile(r"(?<!\S)[(（]?([A-H])[.．:：、)）]\s*")
ANSWER = re.compile(
    r"^[【\[]?(?:正确答案|参考答案|标准答案|答案|答|answer|solution)[】\]]?\s*[:：]?\s*", re.I
)
EXPLAIN = re.compile(
    r"^[【\[]?(?:参考解析|答案解析|解析|分析|explanation|rationale)[】\]]?\s*[:：]?\s*", re.I
)
CHAPTER = re.compile(
    r"^(?:第[一二三四五六七八九十百零〇\d]+[章节篇]|(?:chapter|unit|ch\.?)\s*\d+\b|\d+\.\d+(?:\.\d+)*\s+)",
    re.I,
)


def chunk_sections(text, previous):
    buf = []
    for line in text.splitlines():
        clean = line.strip()
        plain = clean.lstrip("# ").strip()
        if (
            plain
            and len(plain) < 160
            and not TYPE.match(plain)
            and not ANSWER.match(plain)
            and (clean.startswith("#") or CHAPTER.match(plain))
        ):
            if buf:
                yield previous, "\n".join(buf)
            previous, buf = plain, []
        else:
            buf.append(line)
    if buf or not text.strip():
        yield previous, "\n".join(buf)


def language(s):
    return "zh" if re.search(r"[\u3400-\u9fff]", s) else "en"


def base(src, page, title, text, name, kind="knowledge", questions=None):
    ref = f"{src.name} / {title} / P.{page}"
    return Entry(
        subject_id=src.subject_id,
        chapter_id=hashlib.sha256(title.encode()).hexdigest()[:16],
        chapter_title=title,
        source_file_id=src.key,
        source_page=page,
        knowledge_point=name[:180],
        original_definition=text[:16000],
        simplified_explanation=text[:16000],
        importance_level=3,
        difficulty_level=3,
        keywords=[],
        memory_method="联系原文复述要点",
        related_questions=questions or [],
        answer_reference=ref,
        generation_source="platform_ai",
        review_status="approved",
        content_type=kind,
        source_section=title,
        confidence=0.45 if kind == "other" else 0.94,
    )


def answer_value(kind, options, answer, letters):
    if not answer:
        return ""
    if kind == "boolean":
        normalized = answer.strip(" .。()（）").casefold()
        if normalized in ("是", "对", "正确", "√", "✓", "true", "t", "yes"):
            return options[0]
        if normalized in ("否", "错", "错误", "×", "✗", "false", "f", "no"):
            return options[1]
    if not options or answer in options:
        return answer
    keys = re.sub(r"[\s,，、;；.。()（）\[\]]", "", answer.upper())
    if re.fullmatch("[A-H]+", keys) and all(k in letters for k in keys):
        if len(set(keys)) == 1 or kind == "multiple":
            return "\n".join(v for k, v in letters.items() if k in keys)
    raise ValueError("答案与选项不匹配，已保留题干")


def extract(src, page, title, text, problem):
    # Keep option and answer markers as delimiters even in compact single-line material.
    text = re.sub(
        r"(?<!\n)(?<!^)(?<!参考)(?<!正确)(?<!标准)(?<!【)(?=【(?:答案|解析|参考答案)】|(?:参考答案|正确答案|答案|解析|Answer|Explanation)\s*[:：])",
        "\n",
        text,
    )
    text = re.sub(r"\s+(?=[(（]?[A-H][.．、)）]\s*)", "\n", text)
    blocks = []
    group = ""
    current = None
    field = "stem"
    answer_table = False
    for raw in text.splitlines():
        line = raw.strip().lstrip("# ").strip()
        if not line:
            continue
        if line.lower() in (
            "参考答案",
            "答案汇总",
            "答案",
            "answer key",
            "answers",
            "参考答案：",
            "答案：",
        ):
            answer_table = True
            continue
        if answer_table and NUMBER.match(line):
            matches = list(re.finditer(r"(?:^|\s)(\d+)[.、:：)）]\s*", line))
            for n, m in enumerate(matches):
                matches_q = [b for b in blocks if b.number == m[1]]
                if len(matches_q) == 1:
                    matches_q[0].answer = line[
                        m.end() : matches[n + 1].start() if n + 1 < len(matches) else None
                    ].strip()
                else:
                    problem("答案题号无法唯一定位", line)
            continue
        num = NUMBER.match(line)
        number = num[1] if num else ""
        if num:
            line = line[num.end() :].strip()
        tag = TYPE.match(line)
        explicit = tag is not None
        if tag:
            answer_table = False
            group = TYPES[tag[1].lower()]
            line = line[tag.end() :].strip()
            if not number and (num := NUMBER.match(line)):
                number = num[1]
                line = line[num.end() :].strip()
            if not line:
                current = None
                continue
        if current and not number and not explicit:
            explanation = EXPLAIN.match(line)
            answer = ANSWER.match(line)
            opt = OPTION.match(line)
            if explanation or answer:
                marker = explanation or answer
                field = "explanation" if explanation else "answer"
                setattr(current, field, line[marker.end() :].strip())
                continue
            if opt:
                current.options[opt[1]] = line[opt.end() :].strip()
                field = "option"
                continue
        standalone = bool(
            re.search(
                r"_{2,}|[?？]$|^(?:简述|试述|论述|什么是|请说明|请解释|What |Why |How )", line, re.I
            )
        )
        if (
            not current
            or number
            or explicit
            or standalone
            or (field == "option" and len(current.options) > 1)
        ):
            current = SimpleNamespace(
                stem=line,
                number=number,
                group=group,
                answer="",
                explanation="",
                options={},
                raw=raw,
            )
            blocks.append(current)
            field = "stem"
        elif field == "option":
            current.options[next(reversed(current.options))] += " " + line
        else:
            setattr(current, field, (getattr(current, field) + "\n" + line).strip())
    questions = []
    points = []
    for b in blocks:
        stem = b.stem.strip()
        if not stem:
            continue
        kind = b.group
        opts = list(b.options.values())
        lang = language(stem)
        confidence = 0.98
        if opts and kind not in ("multiple", "choice"):
            kind = (
                "multiple"
                if re.search(r"多选|select all|choose (two|three)", stem, re.I)
                or re.fullmatch(r"[A-H][A-H,、， ]+", b.answer)
                else "choice"
            )
            confidence = 0.88
        if not kind or (kind == "knowledge" and b.answer):
            confidence = 0.74
            if re.search(r"_{2,}|（\s*）|\(\s*\)", stem):
                kind = "blank"
            elif re.match(r"试论|论述|Discuss ", stem, re.I):
                kind = "essay"
            elif (
                re.match(r"简述|试述|什么是|请说明|请解释|Explain |Describe ", stem, re.I)
                or stem.endswith(("?", "？"))
                or b.answer
            ):
                kind = "short"
            elif re.search(r"是指|定义为|是|[:：]| is | refers to ", stem):
                kind = "knowledge"
            else:
                kind = "other"
        if kind in ("knowledge", "other"):
            label = re.split(r"[:：。\n]|是指|定义为|是| is | refers to ", stem, maxsplit=1)[
                0
            ].strip()[:72]
            if not label or len(label) > 53:
                label = title
            if kind == "other":
                label = "其他内容 · " + title
            points.append(base(src, page, title, stem, label, kind))
            continue
        if kind == "boolean" and not opts:
            opts = ["正确", "错误"] if lang == "zh" else ["True", "False"]
        if kind in ("choice", "multiple") and (len(set(opts)) != len(opts) or len(opts) < 2):
            problem("选项不完整，已按未分类保留", b.raw)
            points.append(
                base(
                    src, page, title, stem + "\n" + "\n".join(opts), "其他内容 · " + title, "other"
                )
            )
            continue
        try:
            ans = answer_value(kind, opts, b.answer, b.options)
        except ValueError as e:
            problem(str(e), b.raw)
            ans = ""
        try:
            questions.append(
                Exercise(
                    question=stem,
                    standard_answer=ans,
                    kind=kind,
                    options=opts,
                    language=lang,
                    explanation=b.explanation,
                    source_page=page,
                    source_question_number=b.number,
                    source_section=title,
                    source_reference=f"{src.name} / {title} / P.{page}"
                    + (f" / Q{b.number}" if b.number else ""),
                    confidence=confidence,
                )
            )
        except ValueError:
            problem("题目格式错误", b.raw)
    if questions:
        if points and points[-1].content_type == "knowledge":
            points[-1].related_questions = questions
        else:
            points.append(
                base(src, page, title, title, title + " · 章节练习", "questions", questions)
            )
    return points


class Structured(BaseModel):
    items: list[dict] = Field(max_length=120)


def model_extract(src, page, title, text, uid, problem):
    data = provider.complete(
        uid,
        "analysis",
        "只抽取原文中确实出现的完整知识主题和题目。知识项包含 knowledge_point、original_definition（逐字引用）、simplified_explanation、keywords、related_questions。每道题包含 question（原题）、kind（choice,multiple,boolean,blank,short,definition,essay）、options、standard_answer（多选每行一个选项原文）、explanation、source_question_number、confidence。只摘录与该题明确关联的现成答案，没有答案填空字符串。禁止创作新题、猜测答案或更改章节。",
        dict(
            text=text,
            chapter_title=title,
            source_file_id=src.key,
            subject_id=src.subject_id,
            source_page=page,
        ),
        Structured,
    )
    points = []
    for raw in data.items:
        try:
            definition = raw["original_definition"].strip()
            if not definition or definition not in text:
                raise ValueError
            e = base(src, page, title, definition, raw["knowledge_point"])
            e.simplified_explanation = raw.get("simplified_explanation") or definition
            e.keywords = raw.get("keywords") or []
            for item in raw.get("related_questions", []):
                try:
                    stem = item["question"].strip()
                    if stem not in text or any(o not in text for o in item.get("options", [])):
                        raise ValueError
                    # Accept only an explicitly labelled answer in this question's own span.
                    tail = text.split(stem, 1)[1]
                    span = re.split(r"\n\s*(?:\d+[.、)]|【[^】]+题】)", tail, maxsplit=1)[0]
                    ans = item.get("standard_answer") or ""
                    explicit = re.search(
                        r"(?:参考答案|标准答案|答案|answer|答)[】\s]*[:：]?\s*([^\n]+)", span, re.I
                    )
                    if ans and (not explicit or ans.strip() != explicit[1].strip()):
                        ans = ""
                    q = Exercise.model_validate(
                        {
                            **item,
                            "language": language(stem),
                            "standard_answer": ans,
                            "source_page": page,
                            "source_section": title,
                            "source_reference": e.answer_reference,
                            "origin": "material",
                            "manually_edited": False,
                        }
                    )
                    e.related_questions.append(q)
                except (ValueError, KeyError, TypeError, AttributeError):
                    problem("模型题目无法核对原文", text)
            points.append(Entry.model_validate(e.model_dump()))
        except (ValueError, KeyError, TypeError, AttributeError):
            problem("模型知识点未通过原文校验", text)
    return points


def workbook(src, pages, problem):
    """Join answer tables to complete questions, including options split over DOCX page breaks."""
    lines = [
        (n, row.strip())
        for n, page in pages.items()
        for row in page.splitlines()
        if row.strip() and row.strip() not in ("Top of Form", "Bottom of Form")
    ]
    if not lines:
        return None
    title = src.name
    groups = {}

    def put(n, stem, kind, opts, answer, number):
        lang = language(stem)
        try:
            value = answer_value(kind, opts, answer, dict(zip("ABCDEFGH", opts, strict=False)))
        except ValueError as exc:
            problem(n, title, stem, str(exc))
            value = ""
        q = Exercise(
            question=stem,
            kind=kind,
            language=lang,
            options=opts,
            standard_answer=value,
            source_reference=f"{src.name} / {title} / P.{n} / Q{number}",
            source_page=n,
            source_section=title,
            source_question_number=str(number),
            confidence=0.97,
        )
        groups.setdefault(title, []).append(q)

    pos = next(
        (
            i
            for i, (_, line) in enumerate(lines)
            if line.casefold() in ("answer key", "答案汇总", "参考答案")
        ),
        None,
    )
    if pos and pos + 1 < len(lines) and not any(CHAPTER.match(line) for _, line in lines[:pos]):
        rows = []
        for n, line in lines[:pos]:
            opt = OPTION.match(line)
            if opt and rows:
                rows[-1][2].append(line[opt.end() :].strip())
            elif line and not TYPE.match(line):
                rows.append((n, NUMBER.sub("", line), []))
        keys = [NUMBER.sub("", line) for _, line in lines[pos + 1 :]]
        if all(re.fullmatch("[A-H](?: +[A-H])*", v) for v in keys):
            keys = [v for k in keys for v in k.split()]
        if rows and len(rows) == len(keys) and all((len(o) >= 2 or "__" in t) for _, t, o in rows):
            for i, (n, stem, opts) in enumerate(rows):
                put(n, stem, "choice" if opts else "blank", opts, keys[i], i + 1)
    elif any("Column A | Column B" in line for _, line in lines):
        columns = {}
        sub = "1"
        for n, line in lines:
            if CHAPTER.match(line):
                if columns:
                    return None
                title = line
            elif re.fullmatch(r"Question \d+", line):
                sub = line.split()[1]
            elif "|" in line and not line.startswith("Column A"):
                columns.setdefault(sub, []).append((n, line))
            elif re.search(r"\d+[–-][A-H]", line):
                number = re.search(r"Question (\d+)", line)
                part = number[1] if number else "1"
                rows = columns.pop(part, [])
                keys = dict(re.findall(r"(\d+)[–-]([A-H])", line))
                opts = [OPTION.sub("", row.split("|", 1)[1].strip()) for _, row in rows]
                if len(keys) != len(rows):
                    return None
                for i, (page, t) in enumerate(rows, 1):
                    put(
                        page,
                        NUMBER.sub("", t.split("|")[0].strip()),
                        "matching",
                        opts,
                        keys[str(i)],
                        part + "." + str(i),
                    )
        if columns:
            return None
    elif any(re.match(r"Answers:\s*1[–.\-]", line, re.I) for _, line in lines):
        pending = []
        sub = ""
        for n, line in lines:
            if CHAPTER.match(line):
                if pending:
                    return None
                title = line
            elif line.lower().startswith("question "):
                sub = line.split()[-1] + "."
            elif line.startswith("Column A"):
                continue
            elif line.lower().startswith("answers:"):
                keys = re.findall(r"\d+\s*[–.\-]\s*(True|False|[A-H])\b", line, re.I)
                if len(keys) != len(pending):
                    return None
                opts = [OPTION.sub("", t.split("|", 1)[1].strip()) for _, t in pending if "|" in t]
                for i, (p, t) in enumerate(pending):
                    put(
                        p,
                        NUMBER.sub("", t.split("|")[0].strip()),
                        "matching" if opts else "boolean",
                        opts or ["True", "False"],
                        keys[i],
                        sub + str(i + 1),
                    )
                pending = []
            else:
                pending.append((n, line))
        if pending:
            return None
    if not groups:
        return None
    return [
        base(src, qs[0].source_page, title, title, title + " · 章节练习", "questions", qs)
        for title, qs in groups.items()
    ]
