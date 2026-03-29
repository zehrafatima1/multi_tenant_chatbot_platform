from ingestion.pipeline import IngestionPipeline

def test_pdf_ingestion():
    pipeline = IngestionPipeline()

    result = pipeline.run(
        tenant_id=1,
        source_type="pdf",
        source_input="sample.pdf"
    )

    assert result.success is True