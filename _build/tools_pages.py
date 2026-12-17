#!/usr/bin/env python3
"""Build the FreePlan Lab tool pages from one data table.

Each page answers the search question in its first two sentences, then gives the
detail, a free/paid table, the FAQ in the same words people search, the matching
video and the sources with the date the numbers were read.

Run: python3 _build/tools_pages.py [slug ...]
"""
import html
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

GA_SNIPPET = """<!-- Google tag (gtag.js) -->
<script async src="https://www.googletagmanager.com/gtag/js?id=G-01NQ46GLC5"></script>
<script>
window.dataLayer = window.dataLayer || [];
function gtag(){dataLayer.push(arguments);}
gtag('js', new Date());
gtag('config', 'G-01NQ46GLC5');
</script>
"""

TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="{desc}">
<meta name="theme-color" content="#FFFFFF">
<link rel="canonical" href="https://freeplanlab.github.io/tools/{slug}.html">
<link rel="icon" href="../assets/favicon.svg" type="image/svg+xml">
<link rel="icon" href="../assets/favicon-32.png" sizes="32x32" type="image/png">
<link rel="apple-touch-icon" href="../assets/apple-touch-icon.png">
<meta property="og:type" content="website">
<meta property="og:site_name" content="FreePlan Lab">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="https://freeplanlab.github.io/tools/{slug}.html">
<meta property="og:image" content="https://freeplanlab.github.io/assets/share.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="FreePlan Lab: the real limit on every free AI plan, checked at the source.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="https://freeplanlab.github.io/assets/share.png">
<link rel="stylesheet" href="../assets/style.css?v=8">
{jsonld}
</head>
<body>
<header class="site"><div class="coverband" aria-hidden="true"></div><span class="vstamp mono" aria-hidden="true">Verified AI tools</span><div class="wrap">
  <a class="brand" href="../index.html"><img class="mark" src="../assets/channel-avatar.jpg" alt="" width="26" height="26"><span class="bname">FreePlan Lab</span></a>
  <nav><a href="../tools.html"><span class="em">🛠️</span>Tools</a><a href="../videos.html"><span class="em">🎬</span>Videos</a><a href="../compare.html"><span class="em">⚖️</span>Compare</a><a href="../trends.html"><span class="em">📈</span>Trends</a><a href="../ask.html"><span class="em">❓</span>Ask</a><a href="https://youtube.com/@freeplanlab"><span class="em">▶️</span>YouTube</a></nav>
</div></header>

<main>
<div class="wrap">
  <div class="crumbs mono"><a href="../index.html">FreePlan Lab</a> / <a href="../tools.html"><span class="em">🛠️</span>Tools</a> / <a href="{kindfile}.html">{kindlabel}</a> / {name}</div>
  <div class="toolhead">
    <div class="mono amber">{cat}<span class="sep"> &nbsp;&middot;&nbsp; </span><span class="chk">checked {checked}</span></div>
{logo}    <h1>{h1}</h1>
    <p class="sf">{sub}</p>
  </div>
  <div class="answer">
    <div class="lbl mono">The short answer</div>
    <p>{answer}</p>
  </div>
{howto}{visit_top}
  <div class="stat">
    <div class="fig">{stat_fig}</div>
    <div class="sub">{stat_sub}</div>
  </div>
  <div class="fptable">
  <table class="fp">
    <caption>What the free plan covers, and what it does not. Read on {checked}.</caption>
    <thead><tr><th scope="col">What</th><th scope="col">Free plan</th><th scope="col">Paid plans</th></tr></thead>
    <tbody>
{table}
    </tbody>
  </table>
  </div>
  <div class="cols">
    <div class="box">
      <h3>What you get free</h3>
      <ul>
{free}
      </ul>
    </div>
    <div class="box no">
      <h3>What is not free</h3>
      <ul>
{paid}
      </ul>
    </div>
  </div>
  <div class="notes">
    <h3 class="mono amber" style="margin:0">How the free allowance is metered</h3>
    <ul>
{metered}
    </ul>
  </div>
  <div class="notes">
    <h3 class="mono amber" style="margin:0">What stops you first</h3>
    <ul>
{stops}
    </ul>
  </div>
{extra}  <div class="faq">
    <h3 class="mono amber" style="margin:0 0 6px">{name} free plan: questions people ask</h3>
{faq}
  </div>
{related}{video}  <div class="notes">
    <h3 class="mono amber" style="margin:0">Sources</h3>
    <ul class="src">
{sources}
    </ul>
  </div>
{visit_bottom}  <div class="pagenav">{prev}{next}</div>
</div>
</main>
<footer class="site"><div class="wrap">
  <div class="row"><strong style="color:#94A3B8">FreePlan Lab</strong><span>Honest free-plan limits for AI tools.</span></div>
  <div class="row" style="margin-top:10px"><span>Every limit was read on the company's own page on the date shown. Limits change, so check the source before you build on one.</span></div>
  <div class="row" style="margin-top:10px"><a href="../trends.html"><span class="em">📈</span>Trends</a><a href="../whats-new.html">What&rsquo;s new</a><a href="../index.html#how">How we check</a><a href="https://youtube.com/@freeplanlab"><span class="em">▶️</span>YouTube</a><span>Independent. No paid placements. Some links are affiliate links, and they never change a limit written on this page.</span></div>
</div></footer>
<button id="toTop" type="button" aria-label="Back to top">&uarr;</button>
<script>
(function(){{var b=document.getElementById('toTop');if(!b)return;
b.addEventListener('click',function(){{window.scrollTo({{top:0,behavior:'smooth'}});}});
var on=false;function t(){{var s=window.pageYOffset>700;if(s!==on){{on=s;b.classList.toggle('on',s);}}}}
window.addEventListener('scroll',t,{{passive:true}});t();}})();
</script>
</body>
</html>
"""

CHECKED = "11 December 2026"


def li(items):
    return "\n".join("      <li>%s</li>" % i for i in items)


def rows(items):
    out = []
    for feature, free, kind, paid in items:
        mark = {"y": '<span class="mk y">&#10003;</span> ', "n": '<span class="mk n">&#10005;</span> '}.get(kind, "")
        out.append('      <tr><th scope="row" style="font-weight:650">{f}</th>'
                   '<td class="{k}" data-l="Free plan">{m}{v}</td>'
                   '<td class="w" data-l="Paid plans">{p}</td></tr>'.format(f=feature, k=kind, m=mark, v=free, p=paid))
    return "\n".join(out)


def faq_html(items):
    return "\n".join('    <div class="qa"><h3>%s</h3><p>%s</p></div>' % (q, a) for q, a in items)


def sources_html(items):
    return "\n".join('      <li><a href="%s">%s</a><span class="w">%s</span><span class="u">%s</span></li>' % (u, t, w, u)
                     for u, t, w in items)


def jsonld(name, items, slug):
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [{"@type": "Question", "name": q,
                        "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in items],
    }
    return '<script type="application/ld+json">\n%s\n</script>' % json.dumps(data, ensure_ascii=False, indent=1)


TOOLS = {}


TOOLS["chatgpt"] = dict(
    visit="https://chatgpt.com/",
    name="ChatGPT",
    cat="AI chat assistant",
    checked="17 December 2026",
    h1="Is ChatGPT free?",
    sub="Yes, and it needs no card. What the free plan gives, what it holds back, and the limits that stop you first.",
    title="Is ChatGPT free? Free plan limits and what it holds back | FreePlan Lab",
    desc="Yes, ChatGPT is free and needs no card: unlimited everyday text messages, with separate limits on images, uploads and data analysis. Custom GPTs retired for standard accounts in December 2026, with some workspaces deferred. Read on OpenAI's own pages on 11 December 2026.",
    answer="<b>Yes.</b> ChatGPT is free and asks for no card: you get unlimited everyday text messages, and the tools inside it, image creation, file and image uploads and data analysis, each carry their own limit. What the free plan holds back is the higher rate limits, extra models and more storage of the paid plans. Custom GPTs were never a paid perk: OpenAI retired them across all plans, on the standard date of 11 December 2026, with FedRAMP and approved enterprise workspaces deferred to 28 February 2027. Plugins replace them.",
    stat_fig="Free, no card",
    stat_sub="Unlimited everyday text messages. OpenAI publishes no message count for the free tier, and the tools inside it have separate limits.",
    table=rows([
        ("Everyday text chat", "Yes, unlimited, subject to safeguards against abuse", "y", "Higher rate limits"),
        ("Default model", "GPT-6 Luna, per OpenAI's model guide read 17 December 2026; its free-tier FAQ still names GPT-5.6 Luna", "w", "Model and thinking-level picker from Plus up"),
        ("Web search, uploads, data analysis", "Yes, each with its own usage limit", "y", "Higher limits"),
        ("Image creation", "Yes, with its own limit and a reset time", "y", "Higher limits"),
        ("Voice chats", "Yes, limited", "w", "More voice chats on the paid plans"),
        ("Deep research", "Yes, limited", "w", "Expanded deep research from Plus up"),
        ("Memory and context", "Yes, limited", "w", "Longer memory from Go up"),
        ("Codex on desktop", "Yes, limited", "w", "Expanded access on the paid plans"),
        ("Library storage", "512 MB", "y", "More on the paid plans"),
        ("Custom GPTs", "Retired 11 December 2026 for standard accounts", "n", "Same, though some workspaces have until 28 February 2027"),
        ("Plugins", "The directory is open on every plan", "y", "Which plugins you can install depends on the plan"),
        ("Ads", "May appear in the free tier in some countries", "w", "Not stated in OpenAI's free-tier FAQ"),
        ("Chats used to improve the model", "On by default; you can turn it off", "w", "Same setting, same default"),
    ]),
    free=[
        "OpenAI's pages disagree on the model name. Its pricing page says Free gives unlimited text chats with GPT-6; its free-tier FAQ still says free users have GPT-5.6 Luna with Think for longer reasoning. The site quotes both rather than picking one.",
        "Web search, file and image uploads, data analysis, image creation, and Library with 512 MB of storage. Voice chats, deep research, memory and context, and Codex on desktop are included but marked limited, with no number published.",
        "Plugins, which replaced custom GPTs: OpenAI says the plugin directory is available across ChatGPT plans, and which plugins you can install depends on your plan and workspace.",
        "Everyday text messages are unlimited, subject to safeguards against abuse. Tools such as image creation have their own limits, and ChatGPT shows when you can try again.",
        "The output is yours. OpenAI's terms assign you the rights to it.",
    ],
    paid=[
        "The higher rate limits, extra models and more Library storage on Plus, Pro and Business.",
        "Custom GPTs, which were never a paid personal-plan perk either: they retired across all plans on the standard date of 11 December 2026, with some enterprise and FedRAMP workspaces deferred to 28 February 2027.",
    ],
    metered=[
        "OpenAI publishes no message count for the free tier. It says everyday text messages are unlimited, subject to safeguards against abuse.",
        "The tools are counted separately: data analysis, file and image uploads, and image creation each have their own limit. When one runs out, ChatGPT shows the time you can use it again, and the other tools keep working.",
        "OpenAI's own FAQ warns that the default model and the available limits can change over time, so treat any fixed number you see quoted elsewhere as somebody's guess.",
    ],
    stops=[
        "Image creation, usually. It is the tool most people hit first, and the reset time is shown in the app.",
        "Text chat itself is the last thing to stop, because OpenAI does not publish a message cap for it.",
    ],
    faq=[
        ("Is ChatGPT free forever?",
         "OpenAI does not promise a fixed free tier. Its own FAQ says the default model and the available limits can change over time, so today's free plan is the current state, not a guarantee."),
        ("How many messages do I get on ChatGPT free?",
         "Unlimited everyday text messages, subject to safeguards against abuse. There is no published message count, and any fixed number you see quoted elsewhere is a guess."),
        ("What can I not do on the free plan?",
         "Get the higher rate limits, extra models and more Library storage of Plus, Pro and Business. Custom GPTs are gone too, but not because they were paid: OpenAI retired them across all plans, with the standard date 11 December 2026."),
        ("What happened to custom GPTs?",
         "OpenAI retired them across all plans. The standard date was 11 December 2026 at 10 AM Pacific, and FedRAMP workspaces and enterprise workspaces with an approved deferral have until 28 February 2027. Your conversations with a GPT stay in your chat history. A link to a GPT that was not migrated shows Not Found once the workspace it came from reaches its date, so try the link before you assume it is gone, then ask its creator for the replacement plugin."),
        ("Does ChatGPT free use my chats to train the model?",
         "On personal workspaces, including Free, data sharing is on by default. You can turn off Improve the model for everyone under Settings, then Data controls, and keep your chat history."),
        ("Which model does the free plan use?",
         "OpenAI's model guide, updated on 17 December 2026, says Free and Go use GPT-6 Luna by default in Chat, and that you cannot switch to another model on Free. Its free-tier FAQ still names GPT-5.6 Luna, and its pricing page says GPT-6, so the FAQ is the stale one. What you can do on Free is give the model more time to think for a single message."),
        ("Does ChatGPT free need a credit card?",
         "No. The free tier needs an account, not a payment method."),
    ],
    vid_id="m1aLr0mNqh0",
    vid_title="5 Free AI Tools That Feel Illegal to Know (No Credit Card Needed)",
    vid_url="https://www.youtube.com/watch?v=m1aLr0mNqh0",
    sources=[
        ("https://help.openai.com/en/articles/9275245-chatgpt-free-tier-faq", "ChatGPT Free Tier FAQ",
         "Free tier features, the default model, Think, Library storage, ads, and how the tool limits work."),
        ("https://help.openai.com/en/articles/7730893-data-controls-in-chatgpt", "Data controls in ChatGPT",
         "Improve the model for everyone, on by default on Free, and where the setting lives."),
        ("https://openai.com/chatgpt/pricing/", "Plans and pricing",
         "The Free column: unlimited text chats with GPT-6, and six features marked limited with no number - uploads, image creation, voice chats, deep research, memory and context, and Codex on desktop."),
        ("https://openai.com/policies/terms-of-use/", "Terms of use",
         "You own the output; OpenAI assigns its rights to you."),
        ("https://help.openai.com/en/articles/8554407-gpts-faq", "GPTs in ChatGPT",
         "Custom GPTs are retiring across all plans; existing GPTs are usable only before their applicable retirement date and subject to access permissions."),
        ("https://help.openai.com/en/articles/20001519-custom-gpt-retirement-and-migration-faq", "Custom GPT retirement and migration FAQ",
         "Across all plans, standard retirement 11 December 2026 at 10 AM Pacific, FedRAMP and approved enterprise deferrals 28 February 2027; existing chats stay and plugins replace them."),
        ("https://help.openai.com/en/articles/20001354-choosing-a-model-in-chatgpt", "Choosing a model in ChatGPT",
         "Free and Go use GPT-6 Luna by default in Chat; Think on web and Think harder on mobile give one message more time; the model picker belongs to Plus, Pro and managed workspaces."),
        ("https://help.openai.com/en/articles/20001256-plugins-in-chatgpt", "Plugins in ChatGPT",
         "The plugin directory is available across ChatGPT plans; installing a plugin depends on your plan and workspace."),
    ],
    howto=dict(
        note="Steps read from OpenAI's own help centre on 17 December 2026. The composer is our own screenshot; the other two are OpenAI's.",
        steps=[
            dict(t="Go to chatgpt.com and sign in. A free account is all it takes; the free tier asks for no card.",
                 img="how-chatgpt-composer.jpg", w="980", h="200",
                 alt="The ChatGPT composer: an Ask ChatGPT box with a plus button, a Think button, a microphone and a voice button",
                 cap="Our own screenshot of chatgpt.com, 17 December 2026."),
            "Type in the message box and send. ChatGPT has already picked a model, so you can start on the first message.",
            "On Free the model is GPT-6 Luna and you cannot switch to another one. What you can change is how long it thinks.",
            dict(t="On the web, select Think in the message box before you send. On mobile, open the + menu and select Think harder. That buys one message more time, not a different model.",
                 img="how-chatgpt-thinking.jpg", w="430", h="247",
                 alt="A thinking-effort menu with a slider set to High",
                 cap="OpenAI's own screenshot of the thinking-effort menu, from its help centre. The slider is the paid picker; on Free the same control is the Think button."),
            dict(t="To add a plugin, open Plugins in the sidebar, pick one, read its apps and setup, then select Install plugin. If it asks, select Connect and sign in to that service's own account.",
                 img="how-chatgpt-plugin.jpg", w="900", h="120",
                 alt="A plugin listing with an Install button and a Not now button",
                 cap="OpenAI's own screenshot of a plugin card, from its help centre."),
            "Once a plugin is installed you do not have to call it. ChatGPT uses it when it is relevant. To choose one yourself, type @ and its name, or use + or Plugins in the composer.",
        ],
    ),
    prev=("vids", "Google Vids"),
    next=("gemini-notebook", "Gemini Notebook"),
)

TOOLS["gemini"] = dict(
    visit="https://gemini.google.com/",
    name="Gemini",
    cat="Google's AI assistant",
    checked="13 December 2026",
    h1="Is Gemini free?",
    sub="Yes, with a compute-based allowance instead of a prompt count. What the free tier includes, what it leaves out, and the limit that stops you.",
    title="Is Gemini free? Free plan limits, features and what is paid | FreePlan Lab",
    desc="Yes, Gemini is free with no card: compute-based limits that refresh every 5 hours until a weekly cap, and a 32,000-token context window. Read on Google's own pages on 11 December 2026.",
    answer="<b>Yes.</b> Gemini is free and needs no card, and Google does not publish a prompt count: the allowance is compute based, it refills every 5 hours, and it stops at a weekly limit. The free tier also runs a 32,000-token context window, against 128,000 on Google AI Plus and 1 million on Pro and Ultra.",
    stat_fig="Compute-based, resets every 5 hours",
    stat_sub="No published prompt count. The allowance refills every 5 hours until you reach a weekly limit.",
    table=rows([
        ("Prompts and chats", "A compute-based allowance, refilled every 5 hours", "y", "2x the standard limits on Plus, 4x on Pro, 5x or 20x on Ultra"),
        ("Context window", "32,000 tokens", "y", "128,000 on Plus, 1 million on Pro and Ultra"),
        ("Canvas, Skills, Storybook", "Included", "y", "Higher limits"),
        ("Connected apps, quizzes and flashcards, audio overviews", "Included", "y", "Higher limits"),
        ("Slide generation, screen automation", "Included", "y", "Higher limits"),
        ("Deep Research", "Included, but compute heavy and may be unavailable at peak", "w", "Higher limits"),
        ("Tasks in Gemini", "Included", "y", "Higher limits"),
        ("Image generation with Nano Banana 3", "Included, up to four images at once", "y", "Ten at once on Pro and Ultra"),
        ("Music generation", "Included", "y", "Higher limits"),
        ("Video generation", "No", "n", "Google AI Plus and above"),
        ("Daily brief", "No", "n", "Google AI Plus and above"),
        ("Scheduled actions", "No", "n", "Google AI Plus and above"),
        ("Priority access to new features", "No", "n", "Google AI Ultra"),
        ("Extra AI credits you can buy", "No", "n", "Paid Google AI plans"),
    ]),
    free=[
        "Limits are compute based: the complexity of the prompt, the models and features used, and the length of the chat all spend different amounts. The allowance refreshes every 5 hours until you reach a weekly limit.",
        "Included without a Google AI plan: Canvas, Skills, Storybook, Deep Research, audio overviews, quizzes and flashcards, slide generation, screen automation, connected apps, music generation, image generation with Nano Banana 3, and Tasks in Gemini.",
        "Nano Banana 3 replaced Nano Banana 2 in the Gemini app on 8 December 2026. Free users can generate up to four images at once; Google AI Pro and Ultra get ten.",
        "Google's own tip for making the allowance last: start a new chat when you change topic, so it is not re-reading a long history every time.",
    ],
    paid=[
        "Video generation, the daily brief, scheduled actions and priority access to new features.",
        "Purchased AI credits for extra usage, which are for paid Google AI plans.",
        "The bigger limits: 2x, 4x, or 5x and 20x the standard allowance, and a context window of 128,000 tokens or 1 million.",
    ],
    metered=[
        "Google meters by compute, not by prompt: a short prompt costs very little, a long conversation costs more because the model re-reads the history, a large file costs more again, and Deep Research and video generation cost the most.",
        "Google's own examples: a subject line for an email is very low; a 100-page PDF analysis is medium; a deep competitive research report is high.",
        "The allowance refreshes every 5 hours, and keeps refreshing until you reach the weekly limit.",
    ],
    stops=[
        "Deep Research and other compute-heavy features first, and during periods of high demand Google warns they may be unavailable to users without a Google AI plan.",
        "Free users are limited before paying users when capacity changes.",
        "Then the weekly limit, which ends the refills until the week turns over.",
    ],
    faq=[
        ("Is Gemini free to use?",
         "Yes, with a personal Google account and no card. You get a compute-based allowance that refreshes every 5 hours until a weekly limit."),
        ("How many prompts do I get on Gemini free?",
         "Google does not publish a number. The allowance is compute based, so a short question costs much less than a long file analysis or a Deep Research report."),
        ("What is not included in free Gemini?",
         "Video generation, the daily brief, scheduled actions, priority access to new features, and the extra AI credits you can buy on a paid Google AI plan."),
        ("What context window does free Gemini have?",
         "32,000 tokens. Google AI Plus gets 128,000, and Pro and Ultra get 1 million."),
        ("How often does the Gemini free limit reset?",
         "Every 5 hours, until you reach the weekly limit."),
        ("Does Gemini free lose features at busy times?",
         "Google says compute-heavy features such as Deep Research may be unavailable to users without a Google AI plan during periods of high demand, and that free users are limited before paying users when capacity changes."),
    ],
    vid_id="5fEWnqwJJhg",
    vid_title="Gemini Tasks Is Free: One Run a Day, 15 at Once",
    vid_url="https://www.youtube.com/watch?v=5fEWnqwJJhg",
    sources=[
        ("https://support.google.com/gemini/answer/16275805", "Gemini Apps limits and feature availability",
         "Compute-based limits, the 5 hour refresh, the weekly limit, the plan multipliers, the context windows, the feature table and the high demand warning."),
        ("https://support.google.com/gemini/answer/13594961", "Gemini Apps Privacy Hub",
         "History retention, review of chats, what deleting history does and does not cover."),
        ("https://blog.google/innovation-and-ai/products/gemini-app/nano-banana-3-gemini-app/", "Nano Banana 3 brings new image tools to Gemini",
         "Up to four images at once, and ten for Google AI Pro and Ultra."),
    ],
    howto=dict(
        note="Steps read from Google's Gemini Apps help on 17 December 2026.",
        steps=[
            "Go to gemini.google.com in Chrome, Safari, Firefox, Opera or Edge. Some features work without signing in; your history and the rest need a Google Account.",
            "Type your prompt in the box at the bottom and select Submit.",
            "To work from a file or a photo, select Add files beside the box, then follow the steps on screen.",
            "Open the model picker to see what your account allows. Without a Google AI plan the list is Auto and Hydrogen; Auto picks Hydrogen or a fast, lightweight model and the thinking level for you, and Google says that conserves your usage.",
            "When you pick a model yourself, set the thinking level: Low for a quick answer, higher levels for harder work.",
            "New chat, top left, starts a clean conversation.",
        ],
    ),
    prev=("chatgpt", "ChatGPT"),
    next=("gemini-notebook", "Gemini Notebook"),
)

TOOLS["elevenlabs"] = dict(
    visit="https://try.elevenlabs.io/sg39pegg8m3t",
    visit_rel="sponsored nofollow noopener",
    visit_note='<p class="visitnote">Affiliate link: FreePlan Lab may earn a commission if you sign up through it, at no extra cost to you.</p>',
    name="ElevenLabs",
    cat="Text to speech",
    checked="17 December 2026",
    h1="Is ElevenLabs free?",
    sub="Yes, with 10,000 credits a month and a licence that stops at personal use. What the credits buy, and what ends first.",
    title="Is ElevenLabs free? Free credits, what they buy and the licence catch | FreePlan Lab",
    desc="Yes, ElevenLabs is free with 10,000 credits a month, about ten minutes of speech at 1 credit per character, and the free plan is non-commercial only. Read on ElevenLabs' own pages on 17 December 2026.",
    answer="<b>Yes.</b> ElevenLabs is free with 10,000 credits a month, and on the website text to speech costs 1 credit per character, so that is roughly 1,500 words or ten minutes of finished audio. The catch is the licence: a free account may only be used for non-commercial purposes, and the commercial licence starts on Starter.",
    stat_fig="10,000 credits a month",
    stat_sub="1 credit per character on the website, so about 1,500 words or ten minutes of audio. The credits do not roll over.",
    table=rows([
        ("Text to speech", "1 credit per character, every model on the website", "y", "Same rate, more credits from Starter up"),
        ("Speech to text", "330 credits per minute", "y", "Same rate, more credits"),
        ("Sound effects", "200 credits per generation", "y", "Same rate, more credits"),
        ("Music", "About 900 credits per minute", "y", "Same rate, and commercial use from Starter"),
        ("Images", "Images only, up to 3 a day", "y", "Image and video from Starter"),
        ("Video", "No", "n", "Starter and above"),
        ("Voice design", "Included", "y", "Higher limits"),
        ("Commercial use", "No, free accounts are non-commercial only", "n", "Starter and above"),
        ("Instant voice cloning", "No", "n", "Starter"),
        ("Professional voice cloning", "No", "n", "Creator and above"),
        ("Projects in Studio", "3", "y", "20 on Starter, more above"),
        ("Credit rollover", "No, unused credits are lost", "n", "Up to two months on paid plans"),
    ]),
    free=[
        "10,000 credits a month, shared across the products: text to speech, speech to text, sound effects, voice design and music.",
        "On the website every text to speech model costs 1 credit per character, which is roughly 1,500 words or ten minutes of audio.",
        "Images on the free plan, up to 3 a day.",
        "3 projects in Studio.",
        "You keep the rights to the audio you generate.",
        "Two free regenerations within 2 hours if the text, voice and model stay the same.",
    ],
    paid=[
        "Commercial use. The terms say a free user may only use the service for non-commercial purposes; a free account also has to use a personal email address.",
        "Rollover. Unused credits do not carry over on free. On paid plans they roll over for up to two months.",
        "Instant voice cloning from Starter, professional voice cloning from Creator, and video from Starter up.",
    ],
    metered=[
        "Credits are shared across the products, and each product spends them at its own rate: text to speech 1 per character, speech to text 330 per minute, sound effects 200 per generation, music about 900 per minute, voice isolator 1,000 per minute, dubbing 2,000 to 13,500 per minute depending on the product.",
        "Through the API the rate changes: Eleven v4, v3 and Multilingual v2 cost 1 credit per character, while Turbo, Flash and v3 Conversational cost 0.5.",
        "A single generation in the web app can run to 10,000 characters on Eleven v4 and 5,000 on other models, so one long script can spend the whole month in one click.",
    ],
    stops=[
        "The credits, and fast: one 10,000-character generation on Eleven v4 is the entire free month.",
        "The licence, before the credits, for anything that makes money. Free is non-commercial, so the audio cannot go into paid work, and the commercial licence starts on Starter.",
        "Rollover. Whatever is left on the last day of the cycle is gone.",
    ],
    faq=[
        ("How many free credits does ElevenLabs give?",
         "10,000 credits a month on the free plan, shared across text to speech, speech to text, sound effects, voice design and music."),
        ("How long is 10,000 ElevenLabs credits?",
         "About 10,000 characters of speech, which is roughly 1,500 words or ten minutes of audio, because text to speech on the website costs 1 credit per character."),
        ("Can I use ElevenLabs free commercially?",
         "No. ElevenLabs' terms say a free user may only use the service for non-commercial purposes, and a free account must use a personal email address. The commercial licence starts on Starter."),
        ("Do ElevenLabs free credits roll over?",
         "No. Rollover is a paid-plan feature, for up to two months, and it does not apply to Free."),
        ("What happens when the free credits run out?",
         "Text to speech stops until the credits reset at the next cycle. Unused credits do not carry over on the free plan."),
        ("What else does the free plan include besides voices?",
         "Speech to text, sound effects, voice design, music, images up to 3 a day, and 3 projects in Studio."),
    ],
    vid_id="IkKaDQAAFO8",
    vid_title="ElevenLabs Free Is Not for Commercial Use",
    vid_url="https://www.youtube.com/shorts/IkKaDQAAFO8",
    vid_vertical=True,
    sources=[
        ("https://elevenlabs.io/pricing", "Pricing",
         "10,000 free credits, what each product costs in credits, the per generation character caps, the Studio project counts, and the rollover rules."),
        ("https://elevenlabs.io/terms-of-use", "Terms of use",
         "A free user may only use the service for non-commercial purposes, and a free account must use a personal email address."),
        ("https://elevenlabs.io/affiliates-terms", "Creator Affiliate Program terms",
         "The required attribution statement, and the rule that the affiliate disclosure sits next to the link rather than only in a footer."),
        ("https://elevenlabs.io/docs/eleven-creative/playground/text-to-speech", "Text to Speech product guide",
         "Where the text box is, the voice picker at the bottom left, the settings order of importance, and Generate."),
    ],
    extra="""  <div class="aff">
    <div class="lbl mono amber">Affiliate link</div>
    <p>This is the channel&rsquo;s affiliate link for ElevenLabs. The channel is an independent affiliate and may receive compensation if you sign up through it. It never changes the limit written on this page: 10,000 credits a month, read on ElevenLabs&rsquo; own pricing page.</p>
    <a class="go" href="__VISIT__" target="_blank" rel="sponsored nofollow noopener">Open ElevenLabs &rarr;</a>
    <p class="attr">ElevenLabs and the ElevenLabs logo are registered trademarks or trademarks of ElevenLabs, Inc. Used with permission. FreePlan Lab is not sponsored by, endorsed by, or affiliated with ElevenLabs except as an independent participant in the ElevenLabs Creator Affiliate Program.</p>
  </div>
""",
    logo=("logo-elevenlabs.png", 170, 22, "ElevenLabs"),
    howto=dict(
        note="Steps read from ElevenLabs' own product guide on 17 December 2026.",
        steps=[
            "Open ElevenCreative, ElevenLabs' browser app, and go to Text to Speech. The free plan needs a personal email address and is non-commercial.",
            dict(t="Type or paste your text into the input box on the Text to Speech page.",
                 img="elevenlabs-01-compose.png", alt="ElevenLabs Text to Speech page with the text box, the chosen voice, the character counter and the Generate speech button",
                 cap="The Text to Speech page: the text box, the voice you picked, the character count and Generate speech. Our own screen, December 2026.", w=830, h=615),
            dict(t="Choose the voice from your Voices at the bottom left of the screen.",
                 img="elevenlabs-02-voices.png", alt="ElevenLabs voice picker open, with language and category filters on the left and the list of voices on the right",
                 cap="The voice picker: filter by language and category on the left, pick a voice on the right. Our own screen, December 2026.", w=1098, h=517),
            "Adjust the voice settings if you want to. ElevenLabs ranks the voice first, the model second and the settings third for how much they change the result.",
            "Select Generate to create the audio file.",
            "Watch the character count before you generate: on the website text to speech costs 1 credit per character, so a 10,000-character script spends the whole free month.",
        ],
    ),
    prev=("gamma", "Gamma"),
    next=("antigravity", "Google Antigravity"),
)


def visit_block(t, bottom=False):
    """The one button that sends the reader to the tool itself.

    The URL lives once, on the tool's own table entry, so swapping in an
    affiliate link later is a one-line edit and nothing else changes.
    """
    url = t.get("visit")
    if not url:
        return ""
    label = t.get("visit_label") or t["name"]
    rel = t.get("visit_rel", "noopener")
    cls = "visit bottom" if bottom else "visit"
    note = t.get("visit_note", "")
    return ('  <div class="%s"><a class="visitbtn" href="%s" target="_blank" rel="%s">'
            'Open %s <span class="arw" aria-hidden="true">&#8599;</span></a>%s</div>\n'
            % (cls, html.escape(url, quote=True), rel, label, note))


def video_block(t):
    if not t.get("vid_id"):
        return ""
    url = t["vid_url"]
    return ('  <div class="notes">\n'
            '    <h3 class="mono amber" style="margin:0">Watch the video</h3>\n'
            '    <div class="vidframe%s"><iframe src="https://www.youtube-nocookie.com/embed/%s?rel=0&amp;playsinline=1" '
            'title="%s" loading="lazy" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; '
            'picture-in-picture; fullscreen" allowfullscreen referrerpolicy="strict-origin-when-cross-origin"></iframe></div>\n'
            '    <p class="vidcap">%s. <a href="%s" target="_blank" rel="noopener">Watch it on YouTube &rarr;</a></p>\n'
            '  </div>\n') % (" vertical" if t.get("vid_vertical") else "", t["vid_id"], t["vid_title"], t["vid_title"], url)


ARTICLES = {
    "licence": ("licence.html", "Can you sell what a free plan makes?"),
    "resets": ("resets.html", "When does the free allowance come back?"),
    "export": ("export.html", "Can you get the file out of a free plan?"),
}

RELATED = {
    "elevenlabs": ["licence", "resets"],
    "suno": ["licence", "resets", "export"],
    "leonardo": ["licence", "resets"],
    "ideogram": ["licence", "export"],
    "heygen": ["export", "resets"],
    "descript": ["export", "resets"],
    "capcut": ["export"],
    "otter": ["resets", "export"],
    "gemini": ["resets"],
    "claude": ["resets"],
    "antigravity": ["resets"],
    "gamma": ["resets"],
    "runway": ["resets"],
    "bolt": ["resets"],
    "zapier": ["resets"],
}


def related_html(slug):
    keys = RELATED.get(slug)
    if not keys:
        return ""
    items = "".join(
        '<li><a href="../%s">%s</a></li>' % (ARTICLES[k][0], ARTICLES[k][1]) for k in keys
    )
    return (
        '  <div class="notes">\n'
        '    <h3 class="mono amber" style="margin:0">The question behind this limit</h3>\n'
        "    <ul>\n%s\n    </ul>\n"
        "  </div>\n" % items
    )


def howto_block(t):
    """The steps a viewer needs to actually use the tool, from its own help docs."""
    h = t.get("howto")
    if not h:
        return ""
    def step_html(i, step):
        if isinstance(step, str):
            return '    <li><span class="n">%02d</span><p>%s</p></li>' % (i + 1, step)
        fig = ""
        if step.get("img"):
            fig = ('\n      <figure class="howfig"><a href="../assets/%s" target="_blank" rel="noopener">'
                   '<img src="../assets/%s" alt="%s" loading="lazy" decoding="async" width="%s" height="%s"></a>'
                   '<figcaption>%s <span class="zoom">Tap the picture to see it full size.</span></figcaption></figure>'
                   % (step["img"], step["img"], step.get("alt", ""), step.get("w", ""), step.get("h", ""), step["cap"]))
        return ('    <li><span class="n">%02d</span><div><p>%s</p>%s</div></li>'
                % (i + 1, step["t"], fig))

    items = "\n".join(step_html(i, step) for i, step in enumerate(h["steps"]))
    return ('  <div class="notes howto" id="howto">\n'
            '    <h3 class="mono amber" style="margin:0">How you actually use it</h3>\n'
            '    <p class="howdate">%s</p>\n'
            '    <ol class="steps">\n%s\n    </ol>\n'
            '  </div>\n' % (h["note"], items))


def logo_html(t):
    """The tool's own logo, from its brand or press page, above the question."""
    lg = t.get("logo")
    if not lg:
        return ""
    src, w, h, alt = lg
    return ('    <div class="tlogo"><img src="../assets/%s" alt="%s logo" width="%s" height="%s" '
            'loading="lazy" decoding="async"></div>\n' % (src, alt, w, h))



KIND = {
    "runway": "video", "descript": "video", "heygen": "video", "synthesia": "video",
    "veed": "video", "vids": "video", "capcut": "video", "luma": "video", "invideo": "video",
    "canva": "image", "leonardo": "image", "krea": "image", "firefly": "image",
    "designer": "image", "ideogram": "image",
    "antigravity": "coding", "grok-build": "coding", "github-copilot": "coding", "bolt": "coding",
    "perplexity": "research", "gemini-notebook": "research",
    "chatgpt": "assistants", "gemini": "assistants", "claude": "assistants",
    "gamma": "presentations", "beautiful-ai": "presentations",
    "grammarly": "writing", "jasper": "writing",
    "elevenlabs": "voice", "suno": "music", "otter": "transcription",
    "notion-ai": "notes", "zapier": "automation",
}
KINDFILE = {"video": "video", "image": "image", "coding": "coding", "research": "search",
            "assistants": "assistants", "presentations": "presentations", "writing": "writing",
            "voice": "voice", "music": "music", "transcription": "transcription",
            "notes": "notes", "automation": "automation"}
KINDLABEL = {"video": "Video", "image": "Image &amp; design", "coding": "Coding",
             "research": "Search &amp; Research", "assistants": "General assistants",
             "presentations": "Presentations", "writing": "Writing &amp; proofreading",
             "voice": "Voice", "music": "Music", "transcription": "Transcription",
             "notes": "Notes &amp; documents", "automation": "Automation"}
KINDORDER = ["video", "image", "research", "coding", "assistants", "presentations",
             "writing", "voice", "music", "transcription", "notes", "automation"]

def build(slug, t):
    chk = t.get("checked", CHECKED)
    page = TEMPLATE.format(
        title=t["title"], desc=t["desc"].replace(CHECKED, chk), slug=slug, name=t["name"], cat=t["cat"], checked=chk,
        h1=t["h1"], sub=t["sub"], answer=t["answer"], howto=howto_block(t), logo=logo_html(t),
        stat_fig=t["stat_fig"], stat_sub=t["stat_sub"], table=t["table"],
        free=li(t["free"]), paid=li(t["paid"]), metered=li(t["metered"]), stops=li(t["stops"]),
        extra=t.get("extra", "").replace("__VISIT__", t.get("visit", "")),
        visit_top=visit_block(t),
        visit_bottom=visit_block(t, bottom=True),
        faq=faq_html(t["faq"]),
        related=related_html(slug),
        video=video_block(t),
        sources=sources_html(t["sources"]),
        prev='<a href="%s.html"><span class="lbl">Previous</span>%s</a>' % t["prev"],
        next='<a href="%s.html" style="text-align:right"><span class="lbl">Next</span>%s</a>' % t["next"],
        jsonld=jsonld(t["name"], t["faq"], slug),
        kindfile=KINDFILE[KIND[slug]], kindlabel=KINDLABEL[KIND[slug]],
    )
    page = page.replace("</head>", GA_SNIPPET + "</head>", 1)
    path = os.path.join(ROOT, "tools", slug + ".html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    print("wrote", path, len(page), "bytes")


if __name__ == "__main__":
    from more_tools import DATA as MORE
    TOOLS.update(MORE)
    wanted = sys.argv[1:] or list(TOOLS)
    for s in wanted:
        build(s, TOOLS[s])
