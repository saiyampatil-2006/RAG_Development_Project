import re
import os
import uuid
from typing import List, Dict, Any
from pydantic import BaseModel, Field

class DocumentChunk(BaseModel):
    chunk_id: str
    doc_id: str
    doc_name: str
    section_title: str
    content: str
    start_line: int
    end_line: int
    word_count: int

class DocumentIngestor:
    """
    Header-aware, semantic markdown document chunker.
    Preserves structural headers, section lineage, and line numbers for precise citation.
    """
    def __init__(self, target_chunk_size: int = 350, overlap: int = 50):
        self.target_chunk_size = target_chunk_size
        self.overlap = overlap

    def chunk_file(self, file_path: str) -> List[DocumentChunk]:
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Document file not found: {file_path}")

        doc_name = os.path.basename(file_path)
        doc_id = os.path.splitext(doc_name)[0]

        with open(file_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        return self.chunk_lines(lines, doc_id=doc_id, doc_name=doc_name)

    def chunk_lines(self, lines: List[str], doc_id: str, doc_name: str) -> List[DocumentChunk]:
        chunks: List[DocumentChunk] = []
        current_section = "General Overview"
        current_lines: List[str] = []
        start_line = 1

        header_pattern = re.compile(r"^(#{1,4})\s+(.+)$")

        for idx, line in enumerate(lines, start=1):
            match = header_pattern.match(line.strip())
            if match:
                # If we accumulated previous section lines, chunk them out
                if current_lines:
                    text_block = "".join(current_lines).strip()
                    if text_block:
                        chunks.extend(
                            self._split_block(
                                text_block,
                                doc_id=doc_id,
                                doc_name=doc_name,
                                section_title=current_section,
                                start_line=start_line,
                                end_line=idx - 1
                            )
                        )
                    current_lines = []
                current_section = match.group(2).strip()
                start_line = idx

            current_lines.append(line)

        # Flush remaining lines
        if current_lines:
            text_block = "".join(current_lines).strip()
            if text_block:
                chunks.extend(
                    self._split_block(
                        text_block,
                        doc_id=doc_id,
                        doc_name=doc_name,
                        section_title=current_section,
                        start_line=start_line,
                        end_line=len(lines)
                    )
                )

        return chunks

    def _split_block(
        self,
        text: str,
        doc_id: str,
        doc_name: str,
        section_title: str,
        start_line: int,
        end_line: int
    ) -> List[DocumentChunk]:
        words = text.split()
        if len(words) <= self.target_chunk_size:
            chunk_id = f"{doc_id}_{start_line}_{end_line}_{uuid.uuid4().hex[:6]}"
            return [
                DocumentChunk(
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    doc_name=doc_name,
                    section_title=section_title,
                    content=text,
                    start_line=start_line,
                    end_line=end_line,
                    word_count=len(words)
                )
            ]

        # Sub-chunk if section is large
        result = []
        step = self.target_chunk_size - self.overlap
        for i in range(0, len(words), step):
            sub_words = words[i : i + self.target_chunk_size]
            sub_text = " ".join(sub_words)
            chunk_id = f"{doc_id}_{start_line}_{end_line}_sub{i}_{uuid.uuid4().hex[:6]}"
            result.append(
                DocumentChunk(
                    chunk_id=chunk_id,
                    doc_id=doc_id,
                    doc_name=doc_name,
                    section_title=section_title,
                    content=sub_text,
                    start_line=start_line,
                    end_line=end_line,
                    word_count=len(sub_words)
                )
            )
        return result
