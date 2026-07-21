from open_civic_domain.sql_validation import validate_read_only_sql


def test_allows_bounded_select() -> None:
    result = validate_read_only_sql(
        "select county, count(*) from records group by county",
        allowed_relations={"records"},
        max_rows=100,
    )
    assert result.valid
    assert "LIMIT 100" in (result.normalized_sql or "").upper()


def test_rejects_write_and_unauthorized_relation() -> None:
    assert not validate_read_only_sql("delete from records", allowed_relations={"records"}).valid
    result = validate_read_only_sql("select * from secrets", allowed_relations={"records"})
    assert not result.valid
    assert any("Unauthorized" in reason for reason in result.reasons)


def test_rejects_comment_bypass() -> None:
    assert not validate_read_only_sql(
        "select * from records -- drop", allowed_relations={"records"}
    ).valid
