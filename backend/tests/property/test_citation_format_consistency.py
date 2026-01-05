"""
Property-based tests for citation format consistency.

Feature: knowledgeops-in-a-box, Property 20: Citation Format Consistency
Validates: Requirements 7.3
"""

import pytest
import uuid
from hypothesis import given, strategies as st, assume
from typing import List, Dict, Any, Optional

from services.chat_engine import ChatEngine, Citation
from services.chroma_service import QueryResult


class TestCitationFormatConsistency:
    """Property-based tests for citation format consistency."""
    
    @given(
        filename=st.text(min_size=1, max_size=100),
        page_number=st.integers(min_value=1, max_value=9999)
    )
    def test_pdf_citation_format_consistency(self, filename, page_number):
        """
        Property 20: Citation Format Consistency
        For any PDF document with document references, citations should follow the correct format: 
        [filename, page X] for PDFs.
        **Validates: Requirements 7.3**
        """
        # Clean filename to avoid issues with special characters
        clean_filename = filename.strip()
        assume(clean_filename)  # Ensure non-empty filename
        
        # Create citation for PDF
        citation = Citation(
            document_id=str(uuid.uuid4()),
            filename=clean_filename,
            page_number=page_number,
            file_type="pdf"
        )
        
        # Format citation
        formatted = citation.format()
        
        # Verify PDF citation format: [filename, page X]
        expected_format = f"[{clean_filename}, page {page_number}]"
        assert formatted == expected_format, (
            f"PDF citation format incorrect. Expected: {expected_format}, Got: {formatted}"
        )
        
        # Verify format components
        assert formatted.startswith("["), f"PDF citation should start with '[', got: {formatted}"
        assert formatted.endswith("]"), f"PDF citation should end with ']', got: {formatted}"
        assert f"page {page_number}" in formatted, f"PDF citation should contain 'page {page_number}', got: {formatted}"
        assert clean_filename in formatted, f"PDF citation should contain filename '{clean_filename}', got: {formatted}"
    
    @given(
        filename=st.text(min_size=1, max_size=100),
        section_path=st.text(min_size=1, max_size=200),
        file_type=st.sampled_from(["docx", "html"])
    )
    def test_docx_html_citation_format_consistency(self, filename, section_path, file_type):
        """
        Property: For any DOCX or HTML document with document references, citations should 
        follow the correct format: [filename, section path] for DOCX/HTML documents.
        **Validates: Requirements 7.3**
        """
        # Clean inputs
        clean_filename = filename.strip()
        clean_section_path = section_path.strip()
        assume(clean_filename and clean_section_path)
        
        # Create citation for DOCX/HTML
        citation = Citation(
            document_id=str(uuid.uuid4()),
            filename=clean_filename,
            section_path=clean_section_path,
            file_type=file_type
        )
        
        # Format citation
        formatted = citation.format()
        
        # Verify DOCX/HTML citation format: [filename, section path]
        expected_format = f"[{clean_filename}, {clean_section_path}]"
        assert formatted == expected_format, (
            f"{file_type.upper()} citation format incorrect. Expected: {expected_format}, Got: {formatted}"
        )
        
        # Verify format components
        assert formatted.startswith("["), f"{file_type.upper()} citation should start with '[', got: {formatted}"
        assert formatted.endswith("]"), f"{file_type.upper()} citation should end with ']', got: {formatted}"
        assert clean_section_path in formatted, f"{file_type.upper()} citation should contain section path '{clean_section_path}', got: {formatted}"
        assert clean_filename in formatted, f"{file_type.upper()} citation should contain filename '{clean_filename}', got: {formatted}"
    
    @given(
        chunks=st.lists(
            st.fixed_dictionaries({
                'id': st.text(min_size=1, max_size=50),
                'content': st.text(min_size=1, max_size=500),
                'document_id': st.uuids(),
                'filename': st.text(min_size=1, max_size=100),
                'file_type': st.sampled_from(['pdf', 'docx', 'html']),
                'page_number': st.one_of(st.none(), st.integers(min_value=1, max_value=100)),
                'section_path': st.one_of(st.none(), st.text(min_size=1, max_size=100))
            }),
            min_size=1,
            max_size=20
        )
    )
    def test_citation_format_consistency_across_file_types(self, chunks):
        """
        Property: For any collection of document chunks from different file types,
        each citation should follow the correct format for its respective file type.
        **Validates: Requirements 7.3**
        """
        chat_engine = ChatEngine()
        
        # Convert chunk dictionaries to QueryResult objects
        query_results = []
        for chunk_data in chunks:
            # Clean and validate data
            filename = chunk_data['filename'].strip()
            assume(filename)  # Skip if filename is empty after stripping
            
            metadata = {
                'document_id': str(chunk_data['document_id']),
                'filename': filename,
                'file_type': chunk_data['file_type']
            }
            
            # Add type-specific metadata
            if chunk_data['file_type'] == 'pdf' and chunk_data['page_number'] is not None:
                metadata['page_number'] = chunk_data['page_number']
            elif chunk_data['file_type'] in ['docx', 'html'] and chunk_data['section_path']:
                section_path = chunk_data['section_path'].strip()
                if section_path:  # Only add if non-empty
                    metadata['section_path'] = section_path
            
            query_result = QueryResult(
                id=chunk_data['id'],
                content=chunk_data['content'],
                metadata=metadata,
                distance=0.1
            )
            query_results.append(query_result)
        
        # Generate citations
        citations = chat_engine.extract_citations_from_chunks(query_results)
        
        # Verify each citation follows correct format for its file type
        for citation in citations:
            formatted = citation.format()
            
            # Verify basic format structure
            assert formatted.startswith("["), f"Citation should start with '[': {formatted}"
            assert formatted.endswith("]"), f"Citation should end with ']': {formatted}"
            assert citation.filename in formatted, f"Citation should contain filename: {formatted}"
            
            # Verify type-specific format
            if citation.file_type == "pdf":
                if citation.page_number is not None:
                    expected_pattern = f"[{citation.filename}, page {citation.page_number}]"
                    assert formatted == expected_pattern, (
                        f"PDF citation format incorrect. Expected: {expected_pattern}, Got: {formatted}"
                    )
                    assert "page " in formatted, f"PDF citation should contain 'page ': {formatted}"
                else:
                    # Fallback format for PDF without page number
                    expected_pattern = f"[{citation.filename}]"
                    assert formatted == expected_pattern, (
                        f"PDF citation fallback format incorrect. Expected: {expected_pattern}, Got: {formatted}"
                    )
            
            elif citation.file_type in ["docx", "html"]:
                if citation.section_path:
                    expected_pattern = f"[{citation.filename}, {citation.section_path}]"
                    assert formatted == expected_pattern, (
                        f"{citation.file_type.upper()} citation format incorrect. Expected: {expected_pattern}, Got: {formatted}"
                    )
                    assert citation.section_path in formatted, f"{citation.file_type.upper()} citation should contain section path: {formatted}"
                else:
                    # Fallback format for DOCX/HTML without section path
                    expected_pattern = f"[{citation.filename}]"
                    assert formatted == expected_pattern, (
                        f"{citation.file_type.upper()} citation fallback format incorrect. Expected: {expected_pattern}, Got: {formatted}"
                    )
            
            else:
                # Unknown file type should use fallback format
                expected_pattern = f"[{citation.filename}]"
                assert formatted == expected_pattern, (
                    f"Unknown file type citation should use fallback format. Expected: {expected_pattern}, Got: {formatted}"
                )
    
    @given(
        filename=st.text(min_size=1, max_size=50),
        file_type=st.text(min_size=1, max_size=20)
    )
    def test_unknown_file_type_fallback_format(self, filename, file_type):
        """
        Property: For any document with an unknown or unsupported file type,
        citations should use the fallback format: [filename].
        **Validates: Requirements 7.3**
        """
        clean_filename = filename.strip()
        clean_file_type = file_type.strip()
        assume(clean_filename and clean_file_type)
        assume(clean_file_type not in ["pdf", "docx", "html"])  # Ensure unknown type
        
        # Create citation with unknown file type
        citation = Citation(
            document_id=str(uuid.uuid4()),
            filename=clean_filename,
            file_type=clean_file_type
        )
        
        # Format citation
        formatted = citation.format()
        
        # Verify fallback format: [filename]
        expected_format = f"[{clean_filename}]"
        assert formatted == expected_format, (
            f"Unknown file type should use fallback format. Expected: {expected_format}, Got: {formatted}"
        )
        
        # Verify format structure
        assert formatted.startswith("["), f"Fallback citation should start with '[': {formatted}"
        assert formatted.endswith("]"), f"Fallback citation should end with ']': {formatted}"
        assert clean_filename in formatted, f"Fallback citation should contain filename: {formatted}"
        assert "page " not in formatted, f"Fallback citation should not contain 'page ': {formatted}"
    
    @given(
        filename=st.text(min_size=1, max_size=50),
        page_numbers=st.lists(st.integers(min_value=1, max_value=100), min_size=2, max_size=10)
    )
    def test_pdf_citation_format_consistency_across_pages(self, filename, page_numbers):
        """
        Property: For any PDF document, citations should maintain consistent format
        regardless of the page number value.
        **Validates: Requirements 7.3**
        """
        clean_filename = filename.strip()
        assume(clean_filename)
        assume(len(set(page_numbers)) == len(page_numbers))  # Ensure unique page numbers
        
        # Test citation format consistency across different page numbers
        for page_number in page_numbers:
            citation = Citation(
                document_id=str(uuid.uuid4()),
                filename=clean_filename,
                page_number=page_number,
                file_type="pdf"
            )
            
            formatted = citation.format()
            
            # Verify consistent format structure
            expected_format = f"[{clean_filename}, page {page_number}]"
            assert formatted == expected_format, (
                f"PDF citation format inconsistent for page {page_number}. Expected: {expected_format}, Got: {formatted}"
            )
            
            # Verify format components are consistent (focus on structure, not bracket count)
            assert formatted.startswith("["), f"PDF citation should start with '[': {formatted}"
            assert formatted.endswith("]"), f"PDF citation should end with ']': {formatted}"
            assert f", page {page_number}" in formatted, f"PDF citation should contain ', page {page_number}': {formatted}"
            assert clean_filename in formatted, f"PDF citation should contain filename '{clean_filename}': {formatted}"
    
    @given(
        filename=st.text(min_size=1, max_size=50),
        section_paths=st.lists(st.text(min_size=1, max_size=100), min_size=2, max_size=10),
        file_type=st.sampled_from(["docx", "html"])
    )
    def test_docx_html_citation_format_consistency_across_sections(self, filename, section_paths, file_type):
        """
        Property: For any DOCX or HTML document, citations should maintain consistent format
        regardless of the section path value.
        **Validates: Requirements 7.3**
        """
        clean_filename = filename.strip()
        assume(clean_filename)
        
        # Clean section paths and ensure uniqueness
        clean_section_paths = [path.strip() for path in section_paths if path.strip()]
        assume(len(clean_section_paths) >= 2)
        assume(len(set(clean_section_paths)) == len(clean_section_paths))  # Ensure unique paths
        
        # Test citation format consistency across different section paths
        for section_path in clean_section_paths:
            citation = Citation(
                document_id=str(uuid.uuid4()),
                filename=clean_filename,
                section_path=section_path,
                file_type=file_type
            )
            
            formatted = citation.format()
            
            # Verify consistent format structure
            expected_format = f"[{clean_filename}, {section_path}]"
            assert formatted == expected_format, (
                f"{file_type.upper()} citation format inconsistent for section '{section_path}'. "
                f"Expected: {expected_format}, Got: {formatted}"
            )
            
            # Verify format components are consistent (focus on structure, not bracket count)
            assert formatted.startswith("["), f"{file_type.upper()} citation should start with '[': {formatted}"
            assert formatted.endswith("]"), f"{file_type.upper()} citation should end with ']': {formatted}"
            assert f", {section_path}" in formatted, f"{file_type.upper()} citation should contain ', {section_path}': {formatted}"
            assert clean_filename in formatted, f"{file_type.upper()} citation should contain filename '{clean_filename}': {formatted}"
    
    @given(
        citations_data=st.lists(
            st.fixed_dictionaries({
                'filename': st.text(min_size=1, max_size=50),
                'file_type': st.sampled_from(['pdf', 'docx', 'html']),
                'page_number': st.one_of(st.none(), st.integers(min_value=1, max_value=50)),
                'section_path': st.one_of(st.none(), st.text(min_size=1, max_size=50))
            }),
            min_size=1,
            max_size=10
        )
    )
    def test_citation_format_response_consistency(self, citations_data):
        """
        Property: For any collection of citations, the response formatting should be
        consistent and follow the established patterns.
        **Validates: Requirements 7.3**
        """
        chat_engine = ChatEngine()
        
        # Create citations from data
        citations = []
        for i, data in enumerate(citations_data):
            filename = data['filename'].strip()
            assume(filename)  # Skip empty filenames
            
            citation = Citation(
                document_id=f"doc_{i}",
                filename=filename,
                file_type=data['file_type']
            )
            
            # Add type-specific data
            if data['file_type'] == 'pdf' and data['page_number'] is not None:
                citation.page_number = data['page_number']
            elif data['file_type'] in ['docx', 'html'] and data['section_path']:
                section_path = data['section_path'].strip()
                if section_path:
                    citation.section_path = section_path
            
            citations.append(citation)
        
        # Format citations for response
        formatted_response = chat_engine.format_citations_for_response(citations)
        
        if len(citations) == 1:
            # Single citation format
            assert formatted_response.startswith("\n\nSource: "), (
                f"Single citation response should start with '\\n\\nSource: ', got: {formatted_response}"
            )
            citation_text = citations[0].format()
            assert citation_text in formatted_response, (
                f"Single citation response should contain formatted citation: {formatted_response}"
            )
        
        elif len(citations) > 1:
            # Multiple citations format
            assert formatted_response.startswith("\n\nSources:\n"), (
                f"Multiple citations response should start with '\\n\\nSources:\\n', got: {formatted_response}"
            )
            
            # Verify each citation is included with bullet point
            for citation in citations:
                citation_text = citation.format()
                bullet_citation = f"- {citation_text}"
                assert bullet_citation in formatted_response, (
                    f"Multiple citations response should contain '{bullet_citation}': {formatted_response}"
                )
        
        else:
            # Empty citations
            assert formatted_response == "", (
                f"Empty citations should return empty string, got: {formatted_response}"
            )