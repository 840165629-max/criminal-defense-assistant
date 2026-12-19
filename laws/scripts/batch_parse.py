import os
from pathlib import Path
from parsers import WordParser, ContentParser
from manager import CacheManager

FOLDER = Path(os.environ.get("LAW_SOURCE_DIR", "./raw_laws"))
OUT_FOLDER = Path("./__cache__/out")

word_parser = WordParser()
content_parser = ContentParser()
cache = CacheManager()

def parse(doc_file: Path):
    print(doc_file)
    title, desc, content = word_parser.parse_document(doc_file, doc_file.stem)

    filedata = content_parser.parse(None, title, desc, content)
    if not filedata:
        return

    cache.write_law(f"{title}.md", filedata)


def main():
    for doc_file in FOLDER.glob("*.docx"):
        parse(doc_file)


if __name__ == "__main__":
    main()
