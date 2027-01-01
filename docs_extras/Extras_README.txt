6_Extras (added after the main submission; the five required folders are unchanged)

weekly_email_report/   weekly_report_2026-12-31.html - the weekly HTML email, built by
                       1_Source_Code/scripts/weekly_email_report.py --dry-run.
                       Built, not sent: sending needs SMTP settings in .env (not included).

PowerBI_v2/            bluestock_mf_v2.pbix - copy of the submitted report with:
                         - the custom "Bluestock MF" theme (bluestock_theme.json) applied
                         - a new "Data Notes" page: data is simulated (beta ~ 0, alpha not
                           meaningful), AUM 62.74 L Cr covers the top 10 fund houses, amfi_code
                           values are not real AMFI codes, how fund scores are computed.
                       The submitted dashboard/bluestock_mf.pbix is unchanged.
                       Not done: drill-through page, tooltip page, extra pages 5-6.

Scheduled NAV update   1_Source_Code/scripts/scheduled_nav_update.py (code and docs included).
                       Tested live on 31 Dec 2026: 6 schemes updated, 0 failed, 24 new NAV rows
                       (latest NAV date 2026-12-24). Cron installed on the author's WSL
                       (Mon-Fri, 18:30 local time, runs only while WSL is on).
                       Install: python scripts/scheduled_nav_update.py --install-cron
                       Remove:  python scripts/scheduled_nav_update.py --remove-cron

Streamlit app          1_Source_Code/dashboard/app.py (requirements already slimmed for
                       Streamlit Community Cloud). Deployment needs the author's GitHub
                       sign-in at share.streamlit.io, so it is not deployed yet.

Live Streamlit dashboard (deployed): https://mfanalyzer-yjymud7c4vkqvxfsqwkkwu.streamlit.app/
