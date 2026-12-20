// Buying committee and outreach sequences for each account.
// Every sentence uses only facts from the data (job posts, Clay columns), so nothing is invented.
// Contacts' names, emails and phones come only from a private Clay export loaded in the browser.
{
  const PERSONAS = {
    revenue: {
      as: "revenue leader",
      you: "you own the pipeline number while the new team ramps",
      label: "Revenue leader",
      find: "CRO or VP of Sales",
      angle: "owns the pipeline number while the new team ramps",
      impact: "every month a new rep spends ramping is a month of missing pipeline against the target",
      ask: "Who owns the pipeline target while the new reps ramp?",
    },
    sdr: {
      as: "sales development leader",
      you: "you have to hire, onboard and still hit a meetings number this quarter",
      label: "Sales development leader",
      find: "Head or Manager of Sales Development",
      angle: "has to hire, onboard and still hit a meetings number this quarter",
      impact: "meetings booked by an outside team keep the SDR number on track during hiring and onboarding",
      ask: "How are you covering the meetings target while the new SDRs onboard?",
    },
    revops: {
      as: "person building the GTM stack",
      you: "you are building the outbound stack and the data behind it",
      label: "RevOps / GTM systems",
      find: "Head of RevOps or GTM Engineering lead",
      angle: "is building the outbound stack and the data behind it",
      impact: "signal-based lists and tested messaging can feed the stack they are building from day one",
      ask: "Is the outbound data and signal work being built in-house this quarter?",
    },
    marketing: {
      as: "demand gen leader",
      you: "you share the pipeline goal and the target account list with sales",
      label: "Demand generation",
      find: "VP Marketing or Head of Demand Gen",
      angle: "shares the pipeline goal and the target account list with sales",
      impact: "outbound to the same target accounts multiplies the demand programs already running",
      ask: "Does outbound to your target accounts sit with marketing or with sales right now?",
    },
    exec: {
      as: "executive sponsor",
      you: "you decide whether to build outbound in-house or bring in a partner",
      label: "Executive sponsor",
      find: "CEO, Founder or COO",
      angle: "decides whether to build outbound in-house or bring in a partner",
      impact: "a partner can produce meetings in weeks while the in-house team is still being hired",
      ask: "Who should I talk to about pipeline coverage while the GTM team is hired?",
    },
  };

  const personaOf = (title) => {
    const t = (title || "").toLowerCase();
    if (/\b(ceo|founder|coo|chief executive|chief operating)\b/.test(t)) return "exec";
    if (/sales development|\bsdr\b|\bbdr\b|business development|sales team lead/.test(t)) return "sdr";
    if (/revenue operations|revops|sales operations|gtm engineer|growth engineer/.test(t)) return "revops";
    if (/\b(cro|chief revenue)\b|sales|revenue/.test(t)) return "revenue";
    if (/marketing|demand|growth/.test(t)) return "marketing";
    return "revenue";
  };

  // Which three roles to target, based on what the company is hiring.
  function committee(a, people = []) {
    const want = ["revenue", "sdr"];
    if (a.roles.includes("Demand Gen")) want.push("marketing");
    else if (a.roles.some((r) => /RevOps|GTM Engineer/.test(r))) want.push("revops");
    else want.push("exec");

    // People from Clay (private export) or the decision maker's title (public snapshot).
    const found = people.length
      ? people.map((p) => ({ ...p, persona: personaOf(p.title) }))
      : a.hasDm ? [{ title: a.dmTitle, name: a.dmName || "", linkedin: a.dmLinkedin || "", persona: personaOf(a.dmTitle) }] : [];

    const slots = want.map((k) => ({ persona: k, title: PERSONAS[k].find, found: false }));
    const used = new Set();
    // First fill a slot of the same persona, then any slot still open.
    for (const pass of [0, 1]) {
      found.forEach((p, i) => {
        if (used.has(i)) return;
        const s = pass === 0 ? slots.find((x) => !x.found && x.persona === p.persona) : [...slots].reverse().find((x) => !x.found);
        if (s) { Object.assign(s, p, { persona: p.persona, found: true }); used.add(i); }
      });
    }
    // When the company is hiring the SDR leader itself, that seat is empty: say so and route higher.
    const sdr = slots.find((x) => x.persona === "sdr" && !x.found);
    const openReq = a.titles.find((t) => /(manager|head|director).{0,20}(sales|business) development|(sales|business) development.{0,5}manager/i.test(t));
    if (sdr && openReq) sdr.seatOpen = openReq;
    return slots;
  }

  const ROLE_PLURAL = {
    "SDR/BDR": "SDRs", "Account Executive": "AEs", "Demand Gen": "demand gen marketers",
    "RevOps": "RevOps", "GTM Engineer": "GTM engineers", "Sales Leadership": "sales leaders",
  };
  const list = (xs, n = 3) => {
    const a = xs.slice(0, n);
    return a.length < 2 ? a.join("") : a.slice(0, -1).join(", ") + " and " + a[a.length - 1];
  };
  const lower1 = (s) => (s ? s[0].toLowerCase() + s.slice(1) : "");
  const short = (t) => t.replace(/\s*[,(–-].*$/, "").trim();

  function facts(a) {
    const sdrTitles = a.titles.filter((t) => /development|sdr|bdr/i.test(t));
    return {
      co: a.name,
      n: a.gtmOpen,
      n14: a.gtm14d,
      roleList: list(a.roles.map((r) => ROLE_PLURAL[r] || r), 3),
      hasSdr: a.roles.includes("SDR/BDR"),
      sdrTitle: sdrTitles[0] ? short(sdrTitles[0]) : "",
      top: short(a.topJob),
      tools: a.tools.filter((t) => /clay|apollo|outreach|salesloft|zoominfo|instantly|lemlist|smartlead|gong/i.test(t)),
      regions: a.regions,
      evidence: a.evidence,
      whyNow: a.whyNow,
    };
  }

  // Eight touches over 22 days: 3 emails, 3 LinkedIn messages, 2 calls.
  const CADENCE = [
    [0, "Email"], [2, "Call"], [4, "LinkedIn"], [7, "Email"],
    [10, "LinkedIn"], [14, "Call"], [18, "Email"], [22, "LinkedIn"],
  ];

  function sequence(a, c) {
    const f = facts(a);
    const P = PERSONAS[c.persona];
    const hi = c.name ? `Hi ${c.name.split(" ")[0]},` : "Hi there,";
    const first = c.name ? c.name.split(" ")[0] : "";
    const sp = first ? ` ${first}` : "";
    const cm = first ? `, ${first}` : "";
    const hiring = f.n14
      ? `${f.co} has ${f.n} GTM roles open, ${f.n14} of them posted in the last two weeks`
      : `${f.co} has ${f.n} GTM role${f.n === 1 ? "" : "s"} open`;
    const roleLine = f.hasSdr && f.sdrTitle ? `, including ${f.sdrTitle}` : f.top ? `, including ${f.top}` : "";
    const toolLine = f.tools.length ? `Your job posts already mention ${list(f.tools)}, so the outbound budget and stack are in place.` : "";
    const regionLine = f.regions.length > 1 ? `You're hiring GTM in ${list(f.regions)}, and each new market needs meetings before local reps ramp.` : "";
    const sig = "Jose\nIntentSignal";

    const steps = [
      {
        subject: `Pipeline while ${f.co} hires`,
        body: `${hi}\n\n${hiring}${roleLine}. New reps usually need a few months before they book meetings on their own.\n\nAs the ${P.as}, ${P.you}. IntentSignal watches the market for buying signals and books qualified meetings for your reps, so pipeline keeps building while the new team gets up to speed.\n\n${P.ask}\n\n${sig}`,
      },
      {
        subject: "Call script",
        body: `Opener: "Hi${sp}, this is Jose from IntentSignal. I saw ${f.co} is hiring ${f.roleList}. Is now a bad time for 30 seconds?"\n\nWhy I'm calling: "New reps usually take a few months to produce pipeline. We book meetings with accounts that show buying signals, so the team has calls on the calendar while it ramps."\n\nQuestion: "${P.ask}"\n\nVoicemail: "Hi${sp}, Jose from IntentSignal, about the ${f.n} GTM roles you're hiring for. I sent you a short note; worth a look when you have a minute."`,
      },
      {
        subject: "Connection note",
        body: `Hi${sp}, I follow companies building their GTM teams, and ${f.co} stood out with ${f.n} open roles${f.hasSdr ? " including SDRs" : ""}. Would be glad to connect.`,
      },
      {
        subject: `Re: Pipeline while ${f.co} hires`,
        body: `${hi}\n\n${toolLine || regionLine || `${f.evidence[0] ? f.evidence[0][0].toUpperCase() + f.evidence[0].slice(1) + "." : hiring + "."}`}\n\nThat usually means ${P.impact}. We run signal-based outbound on your target accounts, and your reps take the meetings.\n\nWould a 15-minute call next week be useful?\n\n${sig}`,
      },
      {
        subject: "LinkedIn message",
        body: `Thanks for connecting${cm}. One thing I noticed: ${f.evidence.length ? f.evidence.map(lower1).slice(0, 2).join("; ") : lower1(hiring)}. That's usually the moment teams look for pipeline that doesn't depend on reps who are still onboarding. Happy to share how we'd approach ${f.co}'s target accounts.`,
      },
      {
        subject: "Call script",
        body: `Opener: "Hi${sp}, Jose from IntentSignal again. I emailed about pipeline coverage while ${f.co} hires."\n\nTalking point: "${P.impact[0].toUpperCase() + P.impact.slice(1)}."\n\nQuestion: "If meetings with in-market accounts showed up on your reps' calendars next month, who would need to say yes?"\n\nIf not the owner: "Who's the right person to talk to about outbound pipeline?"`,
      },
      {
        subject: `${f.co}: meetings before the new reps ramp`,
        body: `${hi}\n\nA quick way to think about it: the ${f.n} roles you're hiring will take time to fill and ramp. Meetings booked by IntentSignal in the meantime go straight to the reps you already have, and to the new ones as they start.\n\nIf it helps, I can send a short list of ${f.co}'s target accounts that are showing buying signals right now, free.\n\nWant me to put it together?\n\n${sig}`,
      },
      {
        subject: "Last LinkedIn note",
        body: `${first ? first + ", I" : "I"}'ll leave it here so I don't crowd your inbox. If pipeline coverage during the ${f.co} hiring push becomes a priority, I'm one message away. Good luck with the new team.`,
      },
    ];
    return CADENCE.map(([day, channel], i) => ({ day, channel, ...steps[i] }));
  }

  const SEARCH = {
    revenue: "CRO OR \"VP Sales\" OR \"Head of Sales\"",
    sdr: "\"Sales Development\" manager OR head OR director",
    revops: "\"Revenue Operations\" OR RevOps OR \"GTM Engineer\"",
    marketing: "\"Demand Generation\" OR \"VP Marketing\" OR CMO",
    exec: "CEO OR founder OR COO",
  };
  // A people search the user runs by hand on LinkedIn: free, and nothing is automated.
  const linkedinSearch = (a, persona) =>
    "https://www.linkedin.com/search/results/people/?keywords=" + encodeURIComponent(`${a.name} ${SEARCH[persona]}`);

  window.SEQUENCES = { PERSONAS, personaOf, committee, sequence, CADENCE, linkedinSearch };
}
