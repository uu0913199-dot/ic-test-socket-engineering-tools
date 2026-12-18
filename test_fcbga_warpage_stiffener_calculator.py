from fcbga_warpage_stiffener_calculator import evaluate_warpage_and_travel


def test_high_pin_fcbga_backing_plate_reduces_pcb_bow():
    backed = evaluate_warpage_and_travel(pins=1760, body_mm=42.5, pcb_thickness_mm=2.4, force_per_pin_gf=25.0, temp_c=125.0, backing_plate=True)
    unbacked = evaluate_warpage_and_travel(pins=1760, body_mm=42.5, pcb_thickness_mm=2.4, force_per_pin_gf=25.0, temp_c=125.0, backing_plate=False)
    assert backed.total_force_kgf == 44.0
    assert unbacked.estimated_pcb_bow_mm > backed.estimated_pcb_bow_mm * 4.0
    assert backed.min_recommended_working_travel_mm >= 0.35
    assert "Rotary" in backed.lid_recommendation


def test_low_pin_qfn_does_not_require_stiffener():
    qfn = evaluate_warpage_and_travel(pins=32, body_mm=5.0, pcb_thickness_mm=1.6, force_per_pin_gf=25.0, temp_c=25.0, backing_plate=False)
    assert qfn.total_force_kgf == 0.8
    assert "Standard direct PCB" in qfn.stiffener_recommendation
