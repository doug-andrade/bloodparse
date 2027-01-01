"""The class ``BloodParse``. Ported from LiteParse packages/python/liteparse/parser.py, with the program ``bloodparse`` in
place of its Rust bindings."""

from pathlib import Path
from typing import (
    Any,
    Dict,
    Iterator,
    List,
    Optional,
    Tuple,
    Union,
    TYPE_CHECKING,
)

if TYPE_CHECKING:
    from concurrent.futures import Executor

from ._config import public_config, resolve_config
from ._engine import Document, Engine
from ._pool import WorkerPool
from ._results import Files, page_complexity, parse_result, screenshots
from .types import (
    LiteParseConfig,
    PageComplexityStats,
    ParseBatch,
    ParseError,
    ParseResult,
    ScreenshotResult,
)


def _document(file_data: Union[str, Path, bytes]) -> Document:
    if isinstance(file_data, bytes):
        return Document(None, file_data, f"<{len(file_data)} bytes>")
    path = Path(file_data)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")
    if path.is_dir():
        raise ParseError(f"Expected a document, got a directory: {path}")
    absolute = str(path.absolute())
    return Document(absolute, b"", absolute)


class BloodParse:
    """
    A document parser with the options and results of LiteParse's own class.

    Each call starts the program ``bloodparse`` that comes with this package,
    and stops it again. ``pool_size`` keeps some running instead.

    Example:
        >>> from bloodparse import BloodParse
        >>> parser = BloodParse()
        >>> result = parser.parse("document.pdf")
        >>> print(result.text)
    """

    def __init__(
        self,
        *,
        ocr_enabled: Optional[bool] = None,
        ocr_server_url: Optional[str] = None,
        ocr_server_headers: Optional[Dict[str, str]] = None,
        ocr_request_fields: Optional[Dict[str, str]] = None,
        ocr_page_request_fields: Optional[Dict[int, Dict[str, str]]] = None,
        ocr_language: Optional[str] = None,
        tessdata_path: Optional[str] = None,
        ocr_data: Optional[str] = None,
        ocr_cache: Optional[Union[str, Path]] = None,
        ocr_backend: Optional[str] = None,
        max_pages: Optional[int] = None,
        target_pages: Optional[str] = None,
        extract_screenshots: Optional[bool] = None,
        continue_on_page_error: Optional[bool] = None,
        dpi: Optional[float] = None,
        output_format: Optional[str] = None,
        preserve_very_small_text: Optional[bool] = None,
        password: Optional[str] = None,
        quiet: Optional[bool] = None,
        num_workers: Optional[int] = None,
        image_mode: Optional[str] = None,
        extract_images: Optional[bool] = None,
        image_output_dir: Optional[Union[str, Path]] = None,
        extract_links: Optional[bool] = None,
        keep_headers_footers: Optional[bool] = None,
        table_model: Optional[Union[str, Path]] = None,
        keep_clipped_text: Optional[bool] = None,
        normalize_punctuation: Optional[bool] = None,
        extract_annotations: Optional[bool] = None,
        extract_form_fields: Optional[bool] = None,
        extract_structure_tree: Optional[bool] = None,
        extract_blocks: Optional[bool] = None,
        extract_xfa_packets: Optional[bool] = None,
        extract_document_metadata: Optional[bool] = None,
        extract_content_bounds: Optional[bool] = None,
        detect_screenshot_rects: Optional[bool] = None,
        render_form_fields: Optional[bool] = None,
        ocr_failure_fatal: Optional[bool] = None,
        ocr_despeckle_scans: Optional[bool] = None,
        ocr_hedge_delays_ms: Optional[List[int]] = None,
        emit_word_boxes: Optional[bool] = None,
        extract_text_metadata: Optional[bool] = None,
        crop_box: Optional[Tuple[float, float, float, float]] = None,
        skip_diagonal_text: Optional[bool] = None,
        page_orientation_corrections: Optional[List[Tuple[int, int]]] = None,
        include_complexity: Optional[bool] = None,
        extract_vector_graphics: Optional[bool] = None,
        svg_linked_pictures: Optional[bool] = None,
        office_reader: Optional[str] = None,
        include_hidden_cells: Optional[bool] = None,
        pdf_reader: Optional[str] = None,
        old_tables: Optional[bool] = None,
        old_paragraphs: Optional[bool] = None,
        pool_size: Optional[int] = None,
        parse_timeout: Optional[float] = None,
    ):
        """
        Initialize the parser.

        Args:
            ocr_enabled: Whether to enable OCR for scanned documents (default: True)
            ocr_server_url: URL of HTTP OCR server (uses Tesseract if not provided)
            ocr_server_headers: Extra HTTP headers sent with every request to
                ``ocr_server_url`` (e.g. ``{"Authorization": "Bearer <token>"}``)
            ocr_request_fields: Form fields sent as-is with every request to
                ``ocr_server_url``, next to ``file`` and ``language`` (a
                ``language`` entry replaces it). No other field is added
                (default: none)
            ocr_page_request_fields: Per-page form fields, keyed by 1-based
                page number, merged over ``ocr_request_fields`` for that page
                (default: none)
            ocr_language: Language code for OCR (e.g., "eng", "fra"), or
                "auto" to find it on each page, which only the built-in
                Tesseract can (default: "auto")
            tessdata_path: Path to tessdata directory for Tesseract
            ocr_data: Language data for Tesseract: ``"best"``, or ``"fast"``,
                smaller files that read scans in about half the processor
                time, but old scans and tiny print worse. Those are in the folder ``fast`` of
                ``tessdata_path``. Default ``"best"``.
            ocr_cache: Folder that keeps what OCR read, so that parsing the
                same pages again takes a fraction of the time. It is made if
                it isn't there. Its files have the text of your documents,
                and nothing deletes them. Default: none
            ocr_backend: Built-in OCR engine when no ``ocr_server_url`` is set:
                ``"tesseract"`` or ``"ocria-nano"``, which needs LlamaIndex's
                models. Default: ocria-nano where those are installed
                (``lit models pull ocria-nano`` of LiteParse), else Tesseract
            max_pages: Maximum number of pages to parse
            target_pages: Specific pages to parse (e.g., "1-5,10,15-20")
            extract_screenshots: Render parsed pages to PNG and return them in
                ``ParseResult.screenshots``. Default False; PNG payloads can be large.
            continue_on_page_error: Skip page-level PDF extraction failures and
                return them in ``ParseResult.page_errors``. Document-level
                failures remain fatal. Default False.
            dpi: DPI for rendering, OCR and screenshots (default: 250 with
                ocria-nano, else 150)
            output_format: Output format: "json", "text", or "markdown" (default: "json")
            preserve_very_small_text: Whether to preserve very small text
            password: Password for encrypted/protected documents
            quiet: Suppress progress output
            num_workers: How many pages OCR reads, and the layout works on, at once
                (default: CPU cores - 1). Our own PDF reader takes two at most
            extract_links: Render hyperlink annotations as ``[text](url)`` in
                markdown output (default: True). Set False for plain anchor text.
            keep_headers_footers: Keep running headers/footers in markdown
                output instead of stripping repeated page-band lines and page
                chrome (default: False).
            table_model: Learned table-structure model (weights file path).
                Born-digital pages get their tables from the model wherever it
                finds one.
            keep_clipped_text: Keep text hidden by rectangular clips (e.g.
                overflow from a fixed-height table cell) instead of dropping it
                (default: False).
            image_output_dir: Directory where extracted embedded images are
                written. Requires ``extract_images=True`` and returns file
                names/paths in each ``ExtractedImage``.
            normalize_punctuation: Fold native PDF typographic quotes and dashes
                to ASCII (default: True). Set False to keep the source characters.
            extract_images: Extract embedded image bytes and metadata. Defaults
                to False. This is the only option that enables extraction;
                ``image_mode`` controls Markdown presentation independently.
            extract_annotations: Include all PDF annotations as page-scoped
                structured data (default: False).
            extract_form_fields: Include AcroForm widget fields and values as
                page-scoped structured data (default: False).
            extract_blocks: Attach the classified layout blocks to each page as
                ``ParsedPage.blocks`` (default: False).
            extract_structure_tree: Include the tagged-PDF logical structure
                tree as page-scoped structured data (default: False).
            ocr_failure_fatal: Whether a systemic OCR failure (every OCR task
                failed and at least one was a text-sparse page) aborts the whole
                parse (default: True). Set False to keep already-recovered native
                text and return partial results instead of raising — for callers
                that prefer a degraded document over a hard failure.
            ocr_despeckle_scans: Remove dot-screen specks from the OCR raster
                of 1-bit full-page scans on a dotted or dithered background,
                when rendered at 200 dpi or more (default: True). Only pages
                dense with specks are touched; punctuation is kept.
            ocr_hedge_delays_ms: Request-hedging schedule for HTTP OCR, in
                milliseconds. Empty or single-element means no hedging (one
                request per attempt — the default). With multiple delays (e.g.
                ``[0, 5000, 10000]``) each attempt fires a duplicate request at
                every delay and takes the first to succeed, cancelling the rest
                — trades extra OCR-server load for lower tail latency.
            emit_word_boxes: Emit per-word sub-boxes on each text item
                (``TextItem.words``). Default False. Word boxes roughly double
                the text-item payload, so enable only for word-level bbox
                attribution.
            extract_text_metadata: Include rich PDF text metadata on returned
                text items (MCID, glyph width, font metrics/weight/buggy state,
                colors, raw character codes, and ``trailing_space_generated``). Default False.
            crop_box: Restrict output to a page sub-region, as a
                ``(top, right, bottom, left)`` tuple where each value is the
                fraction cropped from that side (top-left origin, each in
                ``[0, 1]``); e.g. ``(0, 0, 0, 0.5)`` keeps the right half. A
                text item survives only if it lies entirely inside the
                remaining rectangle. None (default) keeps the whole page.
            skip_diagonal_text: Drop diagonal text — items whose rotation is
                more than 2° off the nearest right angle (0/90/180/270).
                Default False. Use to exclude rotated watermarks/stamps.
            page_orientation_corrections: Per-page orientation corrections
                from an upstream orientation classifier, as ``(page, angle)``
                pairs: the 1-based page and the clockwise degrees (0, 90, 180
                or 270) by which its content appears rotated. The parser
                counter-rotates those pages before extraction so text,
                reading order, page size and OCR rasters come out upright.
                Applied on top of the PDF's own ``/Rotate``; unlisted or
                out-of-range pages are left unchanged. Default None.
            include_complexity: Compute per-page complexity signals during
                :meth:`parse` and attach them to each page as
                ``ParsedPage.complexity`` (the same :meth:`is_complex` returns).
                Default False; enabling it runs an extra vector-text detection
                pass.
            extract_vector_graphics: Expose page-scoped vector shapes and
                merged horizontal/vertical line segments. Default False.
            svg_linked_pictures: Let SVG files show pictures out of other files
                on this computer. Only for SVG files you trust. LiteParse
                always shows them. Default False.
            office_reader: What reads Office and CSV files. ``"auto"`` reads them
                directly, which takes milliseconds: one page for a document, a page for each sheet
                or slide, each with its text and no ``text_items``. For whatever needs pages it has
                LibreOffice make a PDF, which takes seconds. ``"libreoffice"`` always does, as LiteParse, and
                gives the place of each word. With ``"direct"`` what needs pages is an error, but
                :meth:`screenshot` and :meth:`is_complex` still use LibreOffice. Default ``"auto"``.
            include_hidden_cells: Also read hidden sheets, rows and columns of
                Excel files, hidden text of Word files, and hidden slides. Default False.
            pdf_reader: What reads the text of PDFs. ``"auto"``
                uses bloodparse's own reader for the pages that it understands
                in full, and PDFium for the others and for pictures of pages.
                ``"blood"`` fails on what needs PDFium, but for the pictures
                that OCR reads. The result is meant to be the same with each.
                Default ``"auto"``.
            old_tables: Find tables as before 0.3.0, with the steps of LiteParse.
                A later version will drop this. Default False.
            old_paragraphs: Cut text into paragraphs, titles and lists as before
                0.3.0, with the rules of LiteParse. Default False.
            pool_size: Route :meth:`parse` through a pool of this many
                persistent worker processes instead of starting one each time.
                Call :meth:`close` (or use ``with``) to shut workers down.
            parse_timeout: Hard per-parse deadline in seconds. Requires
                ``pool_size``: On expiry the parse raises :class:`ParseTimeoutError`
                (naming the document) and a fresh worker replaces the killed one.
        """
        options = dict(locals())
        for name in ("self", "pool_size", "parse_timeout"):
            del options[name]
        self._config = resolve_config(options)

        if parse_timeout is not None and pool_size is None:
            raise ValueError("parse_timeout requires pool_size")
        self._pool: Optional[WorkerPool] = None
        if pool_size is not None:
            self._pool = WorkerPool(self._config, pool_size, parse_timeout)

    def close(self) -> None:
        """Shut down pool workers, if pool mode is enabled. Idempotent.

        Without ``pool_size`` this is a no-op. Workers also exit on their own
        when the parent process does, so forgetting to call this leaks
        nothing past interpreter exit.
        """
        if self._pool is not None:
            self._pool.close()

    def warm_up(self) -> None:
        """Block until all pool workers are initialized (no-op without pool).

        Optional: the first parse on each worker waits for its init anyway.
        """
        if self._pool is not None:
            self._pool.warm_up()

    def __enter__(self) -> "BloodParse":
        return self

    def __exit__(self, *exc_info: Any) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def parse(
        self,
        file_data: Union[str, Path, bytes],
    ) -> ParseResult:
        """
        Parse a document file.

        Args:
            file_data: Path to the document file, or raw PDF bytes.

        Returns:
            ParseResult containing the parsed document data.

        Raises:
            ParseError: If parsing fails.
            ParseTimeoutError: In pool mode, if the parse exceeded
                ``parse_timeout`` (the worker process is killed and replaced).
            FileNotFoundError: If the file doesn't exist.
        """
        document = _document(file_data)
        request = {"op": "parse", "text_items_apart": True}
        if self._pool is not None:
            answer, files = self._pool.request(request, document)
        else:
            answer, files = self._request(request, document)
        return parse_result(answer, files, self._config["office_reader"])

    def _request(
        self, request: Dict[str, Any], document: Document
    ) -> Tuple[Any, memoryview]:
        """Carry out one request in a process of its own."""
        with Engine(self._config) as engine:
            return engine.request(request, document)

    async def aparse(
        self,
        file_data: Union[str, Path, bytes],
        *,
        executor: Optional["Executor"] = None,
    ) -> ParseResult:
        """
        Parse a document without blocking the running event loop.

        Args:
            file_data: Path to the document file, or raw PDF bytes.
            executor: Executor to run the parse on. Defaults to the running
                loop's default thread pool.

        Returns:
            ParseResult containing the parsed document data.

        Raises:
            The same exceptions as :meth:`parse`, re-raised on the awaiting
            side.
        """
        # Imported here, not at module scope: `asyncio` costs ~10ms
        import asyncio

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(executor, self.parse, file_data)

    def parse_batches(
        self,
        file_data: Union[str, Path, bytes],
        batch_size: Optional[int] = None,
    ) -> Iterator[ParseBatch]:
        """
        Parse a document in bounded-memory page batches.

        Each yielded batch is an ordinary :class:`ParseResult` covering
        ``batch.start_page`` through ``batch.end_page``, and becomes
        collectible as soon as you advance the iterator — so a loop that does
        not retain batches never holds more than one batch of pages in memory.
        A non-PDF source is converted once, not once per batch.

        Cross-page passes see only the pages in their own batch, so repeated
        header/footer removal and image deduplication are batch-local and the
        output can differ from :meth:`parse`. Prefer :meth:`parse` unless the
        size of the materialized result is the problem.

        Args:
            file_data: Path to the document file, or raw PDF bytes.
            batch_size: Pages materialized per batch (default 25).

        Yields:
            ParseBatch for each page range, in document order.

        Raises:
            ParseError: If parsing fails, or if the parser was constructed
                with ``target_pages`` (ambiguous with generated batch ranges).
                Open errors are raised here, when ``parse_batches`` is called;
                per-batch parse errors are raised from the iterator.
            FileNotFoundError: If the file doesn't exist.
        """
        # Opened here and not in a generator function, so that a missing file or
        # a target_pages conflict raises now, not on the first iteration.
        document = _document(file_data)
        engine = Engine(self._config)
        try:
            opened, _ = engine.request(
                {"op": "open", "batch_size": batch_size}, document
            )
        except BaseException:
            engine.kill()
            raise
        return self._iter_batches(engine, opened["total_pages"], self._config["office_reader"])

    @staticmethod
    def _iter_batches(engine: Engine, total_pages: int, office_reader: str) -> Iterator[ParseBatch]:
        # An iterator that is dropped before its first step never gets here;
        # then the engine stops when it is collected.
        with engine:
            while True:
                batch, files = engine.request({"op": "next", "text_items_apart": True})
                if batch is None:
                    return
                yield ParseBatch(
                    start_page=batch["start_page"],
                    end_page=batch["end_page"],
                    total_pages=total_pages,
                    result=parse_result(batch["result"], files, office_reader),
                )
                del batch, files

    def is_complex(
        self,
        file_data: Union[str, Path, bytes],
    ) -> List[PageComplexityStats]:
        """
        Determine per-page complexity without running a full parse.

        Returns one entry per page with signals (text coverage, images, garbled
        text, vector area) and a ``needs_ocr`` verdict — a cheap pre-OCR check to
        decide whether a document needs advanced parsing.

        Args:
            file_data: Path to the document file, or raw PDF bytes.

        Returns:
            List of PageComplexityStats, one per page.

        Raises:
            ParseError: If the check fails.
            FileNotFoundError: If the file doesn't exist.
        """
        answer, _ = self._request({"op": "is_complex"}, _document(file_data))
        return [page_complexity(page) for page in answer]

    def screenshot(
        self,
        file_path: Union[str, Path],
        *,
        page_numbers: Optional[List[int]] = None,
    ) -> List[ScreenshotResult]:
        """
        Generate screenshots of document pages.

        Office files (DOCX, XLSX, etc.) are made a PDF of first if LibreOffice is
        installed. Plain-text formats cannot be rendered.

        Args:
            file_path: Path to the document file (PDF, DOCX, etc.).
            page_numbers: Specific page numbers to screenshot (1-indexed).
                          If None, screenshots all pages.

        Returns:
            List of ScreenshotResult with PNG image bytes.

        Raises:
            FileNotFoundError: If the file doesn't exist.
            ParseError: If screenshot generation fails.
        """
        answer, files = self._request(
            {"op": "screenshot", "page_numbers": page_numbers},
            _document(Path(file_path)),
        )
        return screenshots(answer, Files(files))

    def get_config(self) -> LiteParseConfig:
        """Return the resolved configuration."""
        return public_config(self._config)

    def __repr__(self) -> str:
        return "BloodParse()"


#: The name in LiteParse's package, for code that comes from there.
LiteParse = BloodParse
