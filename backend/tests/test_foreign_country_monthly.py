"""spending/clean_datalab_foreign_country_monthly.py: 잘못 받은 달·자료를 걸러 내는지 (원본·DB 없이 확인)."""
import sys
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "spending")]
import clean_datalab_foreign_country_monthly as M  # noqa: E402


def test_month_comes_from_download_name():
    assert M.month_of("20261223152238_제주특별자치도_202303-202303_데이터랩_다운로드.zip") == "2023-03"
    for bad in ("20261223142811_제주특별자치도_202512-202611_데이터랩_다운로드", "국가별.zip"):
        with pytest.raises(ValueError, match="한 달짜리"):
            M.month_of(bad)


def test_share_checks_total_and_country_names():
    assert [r[1] for r in M.share_of("2023-03", [["싱가포르", "40.0"], ["중국", "60.2"]])] == ["싱가폴", "중국"]
    with pytest.raises(ValueError, match="비율 이상"):
        M.share_of("2023-03", [["중국", "60.0"]])
    with pytest.raises(ValueError, match="국가 중복"):
        M.share_of("2023-03", [["중국", "50"], ["중국", "50"]])


def test_wrong_month_is_caught_by_amounts():
    amounts = {("2023-03", "전체"): 1_000_000_000}
    M.check_month("2023-03", [["202303", "전체", "1000001"]], amounts)
    with pytest.raises(ValueError, match="다름"):
        M.check_month("2023-03", [["202303", "전체", "2000000"]], amounts)
    with pytest.raises(ValueError, match="자료의 달 202304"):
        M.check_month("2023-03", [["202304", "전체", "1000000"]], amounts)


def test_reads_zip_and_folder_the_same(tmp_path):
    name, body = "1_국가별 관광소비 유형 CSV 다운로드.csv", "\ufeff국가,소비 비율\n중국,100.0\n".encode()
    (tmp_path / "d").mkdir()
    (tmp_path / "d" / name).write_bytes(body)
    with zipfile.ZipFile(tmp_path / "a.zip", "w") as z:
        z.writestr(name, body)
    for p in ("d", "a.zip"):
        assert M.table(M.files_of(str(tmp_path / p)), M.SHARE, p) == [["중국", "100.0"]]
