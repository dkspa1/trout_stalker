"""Privacy policy and terms of use. Plain-language drafts; review before relying on them.
Edit the text here (HTML). Update LEGAL_UPDATED when you change either page."""

LEGAL_UPDATED = "December 11, 2026"

PRIVACY = """
<p>Stocking Reports is a free website that republishes the Maine Department of Inland Fisheries and Wildlife (IFW) fish stocking report and sends email alerts when waters you choose are stocked. This page explains what we collect and what we do with it. The short version: we collect only what we need to send your alerts, and we never sell it.</p>

<h2 style="margin-top:28px">What we collect</h2>
<ul>
<li><strong>Your email address and the waters and counties you follow,</strong> when you sign up for alerts. Each one is stored as a label on your subscription so we only email you about those.</li>
<li><strong>Basic email statistics,</strong> such as whether an alert was delivered, opened or clicked, which our email provider may record to keep delivery working.</li>
<li><strong>Standard web server logs</strong> (such as IP address, browser type and pages requested) kept by our website host when you visit.</li>
<li><strong>Which of our links brought you,</strong> if you arrived from one of our posts, ads or flyers (for example a Facebook post or a QR code). Your browser keeps this note for up to 30 days, in its own storage rather than a cookie, and if you sign up it is saved as a label on your subscription. We use it only to count which posts bring sign-ups, and we only ever share those counts, never who signed up.</li>
</ul>
<p>We do not ask for your {no_ask}, and the site does not use advertising or tracking cookies.</p>{near_me}

<h2 style="margin-top:28px">How we use it</h2>
<ul>
<li>To send the stocking alerts you asked for, and occasional notes about the service (for example, a new feature or a new state).</li>
<li>To keep the site and emails working and to understand, in aggregate, which waters people follow.</li>
</ul>
<p>We do not sell, rent or trade your information, and we do not share it with advertisers. We sometimes run ads on Facebook and Instagram, but we don't put Meta's tracking code on this site and we don't give Meta your email address.</p>

<h2 style="margin-top:28px">Services we use</h2>
<p>These companies handle parts of the service on our behalf, under their own privacy policies:</p>
<ul>
<li><a href="https://buttondown.com/legal/privacy">Buttondown</a> stores subscriber emails and sends our alerts.</li>
<li><a href="https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement">GitHub Pages</a> hosts the website.</li>
<li><a href="https://www.cloudflare.com/privacypolicy/">Cloudflare</a> provides our domain name service.{manage_service}{map_service}{analytics_service}</li>{map_item}
<li><a href="https://policies.google.com/privacy">Google Fonts</a> supplies the site's typefaces, so your browser requests them from Google.</li>
{support_item}
</ul>

<h2 style="margin-top:28px">Your choices</h2>
<ul>
<li><strong>Unsubscribe any time</strong> with the link at the bottom of every email. {manage_item}</li>
<li><strong>Ask us to delete your information</strong> or tell you what we hold: {reach}. We'll act on it within 30 days.</li>
</ul>
<p>We keep your email address while you're subscribed. If you unsubscribe, our email provider may keep a record of the address so you aren't emailed again by mistake.</p>

<h2 style="margin-top:28px">Children</h2>
<p>The site is not directed to children under 13, and we do not knowingly collect their information. If you believe a child has signed up, {reach} and we'll remove them.</p>

<h2 style="margin-top:28px">Changes</h2>
<p>If we change this policy we'll update the date at the top of this page. If a change affects how we use your email address, we'll tell subscribers by email first.</p>

<h2 style="margin-top:28px">Contact</h2>
<p>Questions about privacy: {reach}.</p>
"""

TERMS = """
<p>By using Stocking Reports you agree to these terms. They're short.</p>

<h2 style="margin-top:28px">Not an official source</h2>
<p>Stocking Reports is independent. It is not affiliated with or endorsed by the Maine Department of Inland Fisheries and Wildlife (IFW) or any government agency. We republish information from the <a href="{source_report}">official IFW stocking report</a> and other public sources, and we add our own matching of waters to lakes, maps and totals.</p>

<h2 style="margin-top:28px">No guarantee of accuracy</h2>
<p>We work to keep the information current, but the state's report can change, our processing can make mistakes, and alerts can be delayed or missed. Everything on this site and in our emails is provided "as is", without warranties of any kind. Always check the official report before relying on it.</p>

<h2 style="margin-top:28px">Fishing laws are your responsibility</h2>
<p>A water appearing on this site does not mean it is open to fishing, that you may access it, or that any method or season applies. Many waters have special laws, closures or access limits. Check the <a href="{rules_page}">official fishing laws</a> and respect private property and posted signs.</p>
<p>Where a water page quotes the state's special fishing laws, the text is copied from the Maine Department of Inland Fisheries and Wildlife's list on the date shown. It can be out of date, incomplete or matched to the wrong water, and it is not legal advice. The official fishing laws are what count.</p>

<h2 style="margin-top:28px">Limitation of liability</h2>
<p>To the fullest extent allowed by law, Stocking Reports and its operator are not liable for any loss or damage arising from your use of the site or emails, including missed or inaccurate alerts, trips, fines or citations.</p>

<h2 id="data" style="margin-top:28px">Using our data</h2>
<p>You're welcome to use and share the information for personal, non-commercial purposes. Please don't scrape the site in a way that slows it down, and don't present our pages or data as official IFW material.</p>

<h2 style="margin-top:28px">Changes</h2>
<p>We may update these terms and will change the date at the top of this page when we do. Continuing to use the site means you accept the updated terms.</p>

<h2 style="margin-top:28px">Contact</h2>
<p>To reach us, {reach}.</p>
"""

# Privacy wording that depends on whether the Manage my alerts page is live (manage_api in config.json)
MANAGE_ON = ("To change which waters and counties you follow, use the <strong>Manage my alerts</strong> link in every email; "
             "it opens a private page that only works with your link.")
MANAGE_OFF = "To change which waters or counties you follow, email us and we'll update it."
MANAGE_SERVICE = " It also runs the Manage my alerts page, which looks up and saves your choices with Buttondown when you use it."

# Privacy wording when Cloudflare Web Analytics is on (cf_analytics_token in config.json)
ANALYTICS_SERVICE = (" We also use Cloudflare Web Analytics to count visits: which pages are viewed and which site sent you there. "
                     "It uses no cookies and doesn't follow you to other sites, and we see only totals, never who you are.")

# Privacy wording that depends on whether the zoomable map is on (map_tiles in config.json)
MAP_SERVICE = (" The street map on our Map page is stored with Cloudflare too, so when the map loads, Cloudflare receives your "
               "IP address and browser details, as any web host does.")
MAP_ITEM = ('\n<li>The <a href="https://www.usgs.gov/information-policies-and-instructions/privacy-policies-and-notices">U.S. Geological Survey</a> '
            "supplies the map's aerial photos. Your browser requests them from USGS only when you turn aerial photos on.</li>")
NEAR_ME = ("\n<p>If you tap <strong>Near me</strong> on the map, your browser asks your permission and then gives the page your location "
           "so it can list the closest stocked waters. Your location stays on your device: it is never sent to us or stored.</p>")

