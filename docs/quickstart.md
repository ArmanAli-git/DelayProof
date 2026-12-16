---
title: "Quickstart | RailRadar Docs"
url: "https://railradar.in/docs/quickstart?utm_source=chatgpt.com"
date: 2026-11-08
---

Quickstart | RailRadar Docs
===========================

Quickstart
==========

Get a free API key and make your first request.

### [Create an account](#create-an-account)Copy Anchor Link

[Sign up](/signup?redirect=/developers) with Google or email. You land on the developer dashboard.

### [Activate your free key](#activate-your-free-key)Copy Anchor Link

On the [dashboard](/developers), enter your mobile number to activate API access. You get a key that starts with `rg_`. Copy it and keep it on your server; anyone who has it can use your quota.

### [Make your first request](#make-your-first-request)Copy Anchor Link

This returns the live running status of train 12919. Replace `rg_YOUR_API_KEY` with your key.

cURLJavaScriptPython

Copy Text

    curl "https://api.railradar.in/v1/trains/12919/live" \
      -H "Authorization: Bearer rg_YOUR_API_KEY"

### [Check your usage](#check-your-usage)Copy Anchor Link

Responses to requests made with your key carry your remaining quota in headers. On the free plan:

Copy Text

    X-RateLimit-Limit-Month: 100
    X-RateLimit-Remaining-Month: 99
    X-RateLimit-Limit-Min: 10
    X-RateLimit-Remaining-Min: 9

The [dashboard logs](/developers/logs) list each request the API served, with its status and response time. Requests rejected with `429` count towards your quota but don't appear in the logs.

[Next steps](#next-steps)Copy Anchor Link
-----------------------------------------

-   Try any endpoint from its page: open **Try in Playground**. When you're logged in, your key is filled in for you.
-   Read [Errors](/docs/errors) so your code handles `401`, `403` and `429`.
-   Plans and limits are on [Pricing](/pricing).

[

Introduction

Previous Page

](/docs)[

Authentication

Next Page

](/docs/authentication)

Embedded Content
----------------