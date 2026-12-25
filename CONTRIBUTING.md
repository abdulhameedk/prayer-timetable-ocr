# Contributing

This project welcomes small, evidence-backed contributions that make timetable parsing safer and more general.

1. Open an issue with a minimal **synthetic** OCR input and expected JSON.
2. Add a regression test before changing parsing behavior.
3. Run `python -m unittest discover -s tests -v` and submit the patch.
4. Keep the library offline and dependency-light. Do not hardcode any mosque, personal schedule, account, photo, or confidential data. Never silently invent times; uncertain values need review.

Please do not include images or OCR text containing personal details, store credentials, copyrighted media, or identifiable private information. Do not submit copied proprietary code. Contributions must be your own or permitted to be contributed. No claims of correctness for worship times without verification.
