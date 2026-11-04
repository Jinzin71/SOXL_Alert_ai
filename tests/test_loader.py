import pytest

from soxl_alert.data.loader import DataSchemaError, load_ohlcv

HEADER = "Date,Open,High,Low,Close,Volume\n"


def write(tmp_path, text, name="f.csv", encoding="utf-8"):
    p = tmp_path / name
    p.write_text(text, encoding=encoding)
    return p


def test_iso_and_aliases(tmp_path):
    p = write(
        tmp_path,
        "timestamp,open,high,low,close,volume\n2024-01-03,1,2,0.5,1.5,10\n2024-01-02,1,2,0.5,1.4,10\n",
    )
    d = load_ohlcv(p)
    assert d.meta.file_order == "descending"
    assert d.frame.index.is_monotonic_increasing
    assert list(d.frame.columns) == ["open", "high", "low", "close", "volume"]
    assert d.meta.date_format == "yyyy-MM-dd"


def test_bom_is_stripped(tmp_path):
    p = write(tmp_path, HEADER + "2024-01-02,1,2,0.5,1.5,10\n", encoding="utf-8-sig")
    assert load_ohlcv(p).meta.rows == 1


def test_day_first_inferred(tmp_path):
    p = write(tmp_path, HEADER + "11/03/2010,1,2,0.5,1.5,10\n15/03/2010,1,2,0.5,1.5,10\n")
    d = load_ohlcv(p)
    assert d.meta.date_format == "dd/MM/yyyy"
    assert str(d.frame.index[0].date()) == "2010-03-11"


def test_month_first_inferred(tmp_path):
    p = write(tmp_path, HEADER + "03/11/2010,1,2,0.5,1.5,10\n03/15/2010,1,2,0.5,1.5,10\n")
    assert str(load_ohlcv(p).frame.index[0].date()) == "2010-03-11"


def test_ambiguous_dates_refused(tmp_path):
    p = write(tmp_path, HEADER + "03/04/2010,1,2,0.5,1.5,10\n04/05/2010,1,2,0.5,1.5,10\n")
    with pytest.raises(DataSchemaError, match="ambiguous"):
        load_ohlcv(p)


def test_missing_column_named(tmp_path):
    p = write(tmp_path, "Date,Open,High,Low,Close\n2024-01-02,1,2,0.5,1.5\n")
    with pytest.raises(DataSchemaError, match="volume"):
        load_ohlcv(p)


def test_non_numeric_row_reported(tmp_path):
    p = write(tmp_path, HEADER + "2024-01-02,1,2,0.5,1.5,10\n2024-01-03,1,x,0.5,1.5,10\n")
    with pytest.raises(DataSchemaError, match=r"'high' on file rows \[3\]"):
        load_ohlcv(p)


def test_bad_date_reported(tmp_path):
    p = write(tmp_path, HEADER + "2024-01-02,1,2,0.5,1.5,10\n2024-02-30,1,2,0.5,1.5,10\n")
    with pytest.raises(DataSchemaError, match="Invalid calendar dates"):
        load_ohlcv(p)


def test_manifest_checksum_checked(tmp_path):
    p = write(tmp_path, HEADER + "2024-01-02,1,2,0.5,1.5,10\n")
    d = load_ohlcv(p, manifest_entry={"sha256": "0" * 64})
    assert d.meta.manifest_sha256_ok is False
