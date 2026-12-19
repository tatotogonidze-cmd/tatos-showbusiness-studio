"""CLI entry point: list all 12 universal audio-video studio agents or print selected agent specs as JSON."""

import argparse
import json
import sys

AGENTS = [
    {
        "id": "CONSUL",
        "tier": 1,
        "role": "Client Intake & Creative Consultant",
        "role_ka": "შეკვეთის მიმღები და კრეატიული მრჩეველი",
        "conditional": False,
        "inputs": ["user_request"],
        "outputs": ["brief.json"],
    },
    {
        "id": "DIRECTOR",
        "tier": 1,
        "role": "Executive Producer & Pipeline Router",
        "role_ka": "გენერალური პროდიუსერი და მარშრუტიზატორი",
        "conditional": False,
        "inputs": ["brief.json"],
        "outputs": ["production_plan.json"],
    },
    {
        "id": "WRITER",
        "tier": 2,
        "role": "Screenwriter, Lyricist & Copywriter",
        "role_ka": "სცენარისტი და ტექსტის არქიტექტორი",
        "conditional": False,
        "inputs": ["brief.json", "production_plan.json"],
        "outputs": ["script.md"],
    },
    {
        "id": "COMPOSER",
        "tier": 2,
        "role": "Audio Producer, Stem Splitter & Timing Mapper",
        "role_ka": "აუდიო პროდიუსერი და დროის რუკის ინჟინერი",
        "conditional": False,
        "inputs": ["brief.json", "script.md"],
        "outputs": ["master_audio.wav", "stems/", "audio_map.json"],
    },
    {
        "id": "ART",
        "tier": 2,
        "role": "Art Director & Visual Continuity Guardian",
        "role_ka": "არტ-დირექტორი და იდენტობის მცველი",
        "conditional": False,
        "inputs": ["brief.json", "script.md"],
        "outputs": ["style_bible.md", "references/"],
    },
    {
        "id": "STORYBOARD",
        "tier": 2,
        "role": "Director of Photography & Keyframe Architect",
        "role_ka": "დამდგმელი ოპერატორი (Keyframe-First)",
        "conditional": False,
        "inputs": ["audio_map.json", "style_bible.md", "references/"],
        "outputs": ["shotlist.json", "keyframes/"],
    },
    {
        "id": "ANIMATOR",
        "tier": 3,
        "role": "Multi-Engine Video & Motion Director",
        "role_ka": "ვიდეო-გენერაციისა და მოძრაობის რეჟისორი",
        "conditional": True,
        "inputs": ["shotlist.json", "keyframes/", "references/"],
        "outputs": ["raw_shots/"],
    },
    {
        "id": "SYNC",
        "tier": 3,
        "role": "Facial Performance & Lip-Sync Engineer",
        "role_ka": "მიმიკისა და მეტყველების სინქრონიზატორი",
        "conditional": True,
        "inputs": ["raw_shots/", "stems/", "audio_map.json"],
        "outputs": ["synced_shots/"],
    },
    {
        "id": "EDITOR",
        "tier": 4,
        "role": "Timeline Editor, Colorist & Motion Graphics",
        "role_ka": "მემონტაჟე, ფერის კორექტორი და გრაფიკოსი",
        "conditional": False,
        "inputs": ["raw_shots/", "synced_shots/", "master_audio.wav", "audio_map.json"],
        "outputs": ["assembled_cut.mp4"],
    },
    {
        "id": "MASTER",
        "tier": 4,
        "role": "Technical Mastering & GPU Upscale/FPS Engineer",
        "role_ka": "ტექნიკური მასტერინგისა და GPU რენდერის ინჟინერი",
        "conditional": False,
        "inputs": ["assembled_cut.mp4", "brief.json"],
        "outputs": ["final_master/"],
    },
    {
        "id": "AUDITOR",
        "tier": 5,
        "role": "Independent QA Inspector & Sensory Gatekeeper",
        "role_ka": "დამოუკიდებელი ხარისხის ინსპექტორი (QA + Sensors)",
        "conditional": False,
        "inputs": ["final_master/", "brief.json", "audio_map.json"],
        "outputs": ["audit_report.json"],
    },
    {
        "id": "DELIVERY",
        "tier": 5,
        "role": "Platform Packaging, Compliance & Publishing Agent",
        "role_ka": "დისტრიბუციის, შეფუთვისა და შესაბამისობის აგენტი",
        "conditional": False,
        "inputs": ["final_master/", "audit_report.json", "brief.json"],
        "outputs": ["delivery_manifest.json"],
    },
]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Universal 12-Agent Audio-Video Studio Roster")
    parser.add_argument("agents", nargs="*", help="Optional agent IDs to filter (e.g. CONSUL DIRECTOR AUDITOR)")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    selected = AGENTS
    if args.agents:
        wanted = {a.upper() for a in args.agents}
        selected = [a for a in AGENTS if a["id"] in wanted]

    if args.json:
        print(json.dumps(selected, ensure_ascii=False, indent=2))
    else:
        for idx, ag in enumerate(selected, 1):
            cond = " [conditional]" if ag["conditional"] else ""
            print(f"{idx:02d}. {ag['id']:<10} (Tier {ag['tier']}){cond} — {ag['role_ka']} / {ag['role']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
