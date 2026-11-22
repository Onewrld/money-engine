# Preview-first website agency

Leads CSV -> ranked leads -> preview website + personal 3D pitch page + mockup image per lead
-> automated, compliant email sequence with reply/opt-out/bounce detection.

    python3 -m agency.pipeline leads/today.csv --top 30 --mockups   # build everything
    # upload output/site/ to Netlify, set preview_base_url in agency.json, rerun the line above
    python3 -m agency.mailer load output/campaign.json
    python3 -m agency.mailer run              # dry run: drafts in output/outbox/
    python3 -m agency.mailer run --send       # real sends (needs SMTP_* env vars)
    python3 -m agency.mailer sync             # replies / opt-outs / bounces (needs IMAP_HOST)
    python3 -m agency.mailer status
    python3 -m agency.site clients/example_client.json               # live site for a paying client

Tests: python3 -m unittest discover tests
Read playbook.html for the full plan. Sample leads are fictional (marked SAMPLE).
