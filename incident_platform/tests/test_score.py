#!/usr/bin/env python3
"""
Test evidence score validation and flagging.

Tests the case where AI confidence band and Python-computed band differ
by more than one level, triggering a flag for human review.
"""
import sys
sys.path.insert(0, '.')

from ipf import score, db, config


def test_band_gap():
    """Test band gap calculation."""
    assert score.band_gap("High", "High") == 0
    assert score.band_gap("High", "Medium") == 1
    assert score.band_gap("High", "Low") == 2
    assert score.band_gap("Medium", "Low") == 1
    assert score.band_gap("Low", "Low") == 0
    print("[OK] band_gap works correctly")


def test_should_flag_hypothesis():
    """Test flagging logic."""
    # Same band - no flag
    assert score.should_flag_hypothesis("High", "High") == False
    assert score.should_flag_hypothesis("Medium", "Medium") == False
    
    # One level difference - no flag
    assert score.should_flag_hypothesis("High", "Medium") == False
    assert score.should_flag_hypothesis("Medium", "Low") == False
    
    # Two levels difference - FLAG!
    assert score.should_flag_hypothesis("High", "Low") == True
    assert score.should_flag_hypothesis("Low", "High") == True
    
    print("[OK] should_flag_hypothesis works correctly")


def test_high_vs_low_flag():
    """
    Test case: AI says High confidence, but evidence is weak (Low confidence).
    This should trigger a flag for human review.
    """
    # Create test database with weak evidence
    _db = db.connect(':memory:')
    _cfg = config.load()
    
    # Clear existing data
    _db.execute("DELETE FROM evidence")
    _db.execute("DELETE FROM hyp")
    _db.execute("DELETE FROM incident")
    
    # Create incident record
    _db.execute("INSERT INTO incident (id, status) VALUES (?, ?)", ("INC-TEST", "OPEN"))
    
    # Create incident with only SUSPECTED evidence (weak)
    _db.execute("INSERT INTO evidence (inc, label, asset, source) VALUES (?, ?, ?, ?)",
               ("INC-TEST", "SUSPECTED", "A-1", "log_file"))
    _db.execute("INSERT INTO evidence (inc, label, asset, source) VALUES (?, ?, ?, ?)",
               ("INC-TEST", "SUSPECTED", "A-1", "log_file"))
    
    _db.commit()
    
    # Compute Python-derived band from evidence
    calc_band = score.calculate_hypothesis_confidence(_db, "INC-TEST", _cfg)
    
    print(f"\nTest Case: AI=High, Evidence gives calc={calc_band}")
    
    # AI says High, but evidence is weak
    ai_band = "High"
    
    # Should flag if gap > 1
    should_flag = score.should_flag_hypothesis(ai_band, calc_band)
    gap = score.band_gap(ai_band, calc_band)
    
    print(f"  AI band: {ai_band}")
    print(f"  Calc band: {calc_band}")
    print(f"  Gap: {gap} levels")
    print(f"  Should flag: {should_flag}")
    
    # With SUSPECTED-only evidence, calc should be Low
    assert calc_band == "Low", f"Expected Low, got {calc_band}"
    
    # Gap between High and Low is 2, so flag should be True
    assert should_flag == True, "Should flag when AI=High and Calc=Low"
    
    print("[OK] High vs Low case correctly flagged for human review")


def test_mixed_evidence():
    """Test with mixed CONFIRMED and SUSPECTED evidence."""
    _db = db.connect(':memory:')
    _cfg = config.load()
    
    # Clear and set up
    _db.execute("DELETE FROM evidence")
    _db.execute("DELETE FROM hyp")
    _db.execute("DELETE FROM incident")
    
    _db.execute("INSERT INTO incident (id, status) VALUES (?, ?)", ("INC-MIXED", "OPEN"))
    
    # Mix of CONFIRMED and SUSPECTED
    _db.execute("INSERT INTO evidence (inc, label, asset, source) VALUES (?, ?, ?, ?)",
               ("INC-MIXED", "CONFIRMED", "A-1", "telemetry"))
    _db.execute("INSERT INTO evidence (inc, label, asset, source) VALUES (?, ?, ?, ?)",
               ("INC-MIXED", "CONFIRMED", "A-2", "telemetry"))
    _db.execute("INSERT INTO evidence (inc, label, asset, source) VALUES (?, ?, ?, ?)",
               ("INC-MIXED", "SUSPECTED", "A-3", "log_file"))
    
    _db.commit()
    
    calc_band = score.calculate_hypothesis_confidence(_db, "INC-MIXED", _cfg)
    
    print(f"\nMixed evidence case: calc_band={calc_band}")
    print("[OK] Mixed evidence scoring works")


if __name__ == "__main__":
    print("[TEST] Evidence Score Validation and Flagging")
    print("=" * 60)
    
    test_band_gap()
    test_should_flag_hypothesis()
    test_high_vs_low_flag()
    test_mixed_evidence()
    
    print("\n" + "=" * 60)
    print("[SUCCESS] All evidence score tests passed!")
