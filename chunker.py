# import re
# from langchain_core.documents import Document

# class TelecomSpecChunker:
#     def __init__(self, chunk_size=1500):
#         self.chunk_size = chunk_size
#         # Regex to match 3GPP sections like 4.4, 4.4.1, 4.4.1.1
#         self.section_pattern = re.compile(r'^(\d+\.\d+(?:\.\d+)*)\s+(.*)$', re.MULTILINE)

#     def chunk_spec(self, text, spec_name):
#         # 1. Identify all section boundaries
#         sections = []
#         matches = list(self.section_pattern.finditer(text))
        
#         for i in range(len(matches)):
#             start_idx = matches[i].start()
#             end_idx = matches[i+1].start() if i + 1 < len(matches) else len(text)
            
#             section_title = matches[i].group(0) # e.g., "4.4.1.2 N4 Session Establishment"
#             section_content = text[start_idx:end_idx].strip()
            
#             sections.append({
#                 "title": section_title,
#                 "content": section_content
#             })

#         docs = []
#         for section in sections:
#             content = section["content"]
            
#             # 2. If section is small enough, keep as one Document
#             if len(content) <= self.chunk_size:
#                 docs.append(self._create_doc(content, section["title"], spec_name))
#             else:
#                 # 3. If section is huge (like 4.4.2.2), split it by paragraphs
#                 paragraphs = content.split('\n\n')
#                 current_chunk = ""
#                 for para in paragraphs:
#                     if len(current_chunk) + len(para) < self.chunk_size:
#                         current_chunk += para + "\n\n"
#                     else:
#                         docs.append(self._create_doc(current_chunk.strip(), section["title"], spec_name))
#                         current_chunk = para + "\n\n"
#                 if current_chunk:
#                     docs.append(self._create_doc(current_chunk.strip(), section["title"], spec_name))
        
#         return docs

#     def _create_doc(self, content, section_title, spec_name):
#         # We prepend the section title so the LLM always has context
#         contextual_content = f"SECTION: {section_title}\n\n{content}"
#         return Document(
#             page_content=contextual_content,
#             metadata={
#                 "spec": spec_name,
#                 "section": section_title,
#             }
#         )
    

import re
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_core.documents import Document

class TelecomSpecChunker:
    def __init__(self, chunk_size=2000, chunk_overlap=300):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap
        # Regex to find Major Sections like 4.4, 4.5, 5.1 etc. at the start of a line
        self.major_section_pattern = re.compile(r'^(\d+\.\d+)\s+[A-Z]', re.MULTILINE)
        
        # Internal splitter for large chapters
        self.sub_splitter = RecursiveCharacterTextSplitter(
            chunk_size=self.chunk_size,
            chunk_overlap=self.chunk_overlap,
            separators=["\n\n", "\n", ". ", " ", ""]
        )

    def chunk_spec(self, text, spec_name):
        final_docs = []
        
        # 1. Identify Major Chapter boundaries (4.4, 4.5...)
        matches = list(self.major_section_pattern.finditer(text))
        
        for i in range(len(matches)):
            start_idx = matches[i].start()
            end_idx = matches[i+1].start() if i + 1 < len(matches) else len(text)
            
            # Extract Chapter Header (e.g., "4.4 SMF and UPF interactions")
            # We look at the first line of the match
            full_header = text[start_idx:text.find('\n', start_idx)].strip()
            chapter_content = text[start_idx:end_idx].strip()
            
            # 2. Check if chapter content fits in one chunk
            if len(chapter_content) <= self.chunk_size:
                final_docs.append(self._create_doc(chapter_content, full_header, spec_name, 0))
            else:
                # 3. If too large, split with overlap
                sub_chunks = self.sub_splitter.split_text(chapter_content)
                for j, sub_text in enumerate(sub_chunks):
                    # We still prepend the header to every sub-chunk for context
                    context_text = f"CHAPTER CONTEXT: {full_header}\n\n{sub_text}"
                    final_docs.append(self._create_doc(context_text, full_header, spec_name, j))
                    
        return final_docs

    def _create_doc(self, content, header, spec_name, sub_id):
        return Document(
            page_content=content,
            metadata={
                "spec": spec_name,
                "major_section": header,
                "chunk_index": sub_id
            }
        )