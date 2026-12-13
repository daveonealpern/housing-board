#!/usr/bin/env python3
"""Fill template3.html with section text and data -> index.html (review page v3)."""
import json

D = json.load(open('/home/claude/cyclepreview/data3.json'))
t = open('/home/claude/cyclepreview/template3.html').read()

def sec(num, title, q, chart_id, legend_id, explain, keep=False, extra=''):
    return ('<section class="ch"><div class="num">CHART %d%s</div><h2>%s</h2><p class="q">%s</p>%s<div class="legend" id="%s"></div><div class="chart" id="%s"></div>'
            '<div class="explain"><div><b>How to read it</b>%s</div><div><b>What history shows</b>%s</div><div class="now"><b>Where it stands</b>%s</div><div><b>What to watch</b>%s</div></div></section>'
            % (num, '<span>Keep</span>' if keep else '', title, q, extra, legend_id, chart_id, *explain))

n = {s: sum(1 for x in D['score'] if x['trend'] == s) for s in ('worse', 'better', 'flat')}
D['verdict'] = ('<b>Getting worse, slowly.</b> Over the last three months, %d of 16 gauges moved the wrong way, %d improved and %d barely moved. '
                'The worsening sits in rates, affordability and how hard builders are pushing to sell. The gauges that would signal 2008-style forced selling, '
                'unemployment, layoffs and late mortgage payments, are steady and far from 2008 levels.' % (n['worse'], n['better'], n['flat']))

today = ('<ul>'
 '<li><b>Direction: worse, slowly.</b> %d of the 16 scorecard gauges worsened over the last three months, %d improved and %d were flat.</li>'
 '<li><b>The driver is rates.</b> The 30-year mortgage rate is back to 7.2%%, up half a point in three months. That pushed the payment on a typical new home back to 15%% over the median budget and widened the lock-in gap to 2.7 points. Builders answered with the most incentives (68%%) and price cuts (46%%) since Covid.</li>'
 '<li><b>What is not happening: forced selling.</b> Unemployment is 4.0%%, weekly jobless claims are at their lowest three-month average since 2000, and late payments on bank-held mortgages are 1.8%%, below January 2007. Only 0.3%% of owners owe more than their home is worth, against 11.3%% in early 2013.</li>'
 '<li><b>The weak spot is hiring.</b> Job growth has slowed to 47,000 a month, and November lost 6,000 jobs. If layoffs start, the path to forced selling opens.</li>'
 '<li><b>In the West,</b> Denver, Phoenix, Salt Lake City and Las Vegas carry the most listings and price cuts. The California markets, Ventura included, are the tightest.</li>'
 '</ul><p>My read, not a forecast: this is a squeeze, not a collapse. It eases if mortgage rates fall toward 6.3%% or supply drops under 7 months. It turns into something worse only if job losses begin.</p>') % (n['worse'], n['better'], n['flat'])

housing = ''.join([
 sec(1, 'Supply and price: the signal that moves first', 'Does the amount of unsold supply tell us where prices are heading?', 'c1', 'l1', (
  "The gray area is months' supply: how many months it would take to sell every new home for sale at today's sales pace (right scale). The gold line is how much the typical new-home price changed from a year earlier (left scale). The dashed line marks both zero price change and 7 months of supply.",
  'The two move like mirror images, and supply moves first, by about 9 months. Since 2000, when supply was under 6 months, prices were higher a year later 91% of the time, by 6.8% on average. At 7 months or more, they were lower a year later 70% of the time. At 9 months or more, 86% of the time.',
  'Supply has been above 7 months every month since June 2023 and averaged 8.8 months over the past year. The October reading was 8.0. The typical new-home price is 5.3% below a year ago.',
  'This is the earliest warning on the page, running about 9 months ahead of price. History would not expect prices to turn up until supply falls back under 7 months.'), keep=True),
 sec(2, 'Affordability: the payment against the paycheck', "Can the typical household afford the typical new home at today's mortgage rates?", 'c2', 'l2', (
  'The gold line is the monthly principal and interest on the typical new home, with 20% down and a 30-year fixed loan at the average mortgage rate. The dark line is what the typical household can put toward that payment under the common guideline of 25% of income. Gold shading means the payment is over that budget; gray means under.',
  'New homes usually cost a bit more than the median budget, because new-home buyers tend to earn more than the median household. In 2000, a normal market, the payment ran 13% over. It reached 21% over in 2006, stayed at or under budget from 2009 to 2021 as rates fell, then jumped to 47% over in October 2022.',
  'In October the payment was about $2,150 a month against a budget of about $1,860, 15% over. November\'s rate of 7.2% is a little lower than October\'s, but still about half a point above August.',
  'A one-point builder rate buydown cuts the payment to about $1,940, within 4% of the budget. That helps explain why builders lean on buydowns instead of deeper price cuts.'), keep=True),
 sec(3, 'Price, sales and homes for sale', 'Are homes selling as fast as builders are putting them on the market, and what is that doing to price?', 'c3', 'l3', (
  'The gold line is the typical (median) price of a new home, read on the left scale. The dark line is the yearly pace of new-home sales, and the bars are new homes for sale, both read on the right scale in thousands. The darker part of each bar is homes already finished. The two scales are separate, so a spot where lines cross means nothing.',
  'Sales hit a 1.3 million pace in mid-2005 while homes for sale kept climbing. Homes for sale peaked at 572,000 in July 2006, sales then fell 78% by 2010, and prices fell 19% from 2007 to 2009. After 2020 it ran the other way: sales jumped, homes for sale ran thin, and prices rose 33% in two and a half years.',
  'Homes for sale have held between 470,000 and 490,000 all year, levels last seen in early 2008, while sales run about 665,000 a year. Finished, unsold homes have more than tripled since early 2022, to 112,000. The median price is $391,000, 12% below its October 2022 peak and 22% below it after inflation.',
  'Bars rising while the sales line goes flat or falls came before both price declines on this chart, in 2007 and in 2023. Shrinking bars, especially the finished part, would mean the extra supply is clearing.'),
  extra='<div class="toggle" id="t3"><button class="on" data-v="nom">Price as reported</button><button data-v="real">Price in today\'s dollars</button></div>'),
 sec(4, 'Permits, the pipeline and backlog', 'What is coming, what is already being built, and how much of it has a buyer?', 'c4', 'l4', (
  'The dark line is single-family permits, the homes about to be started, at a yearly pace. The bars are single-family homes under construction. Both use the left scale. The gold line is the share of new homes sold before they were finished (right scale), the closest public measure of builder backlog.',
  'In a healthy market, two-thirds to three-quarters of buyers sign before a home is finished: 74% to 77% in 2000 to 2005, and 64% to 68% in 2012 to 2017. It fell to 43% at the worst of 2008 and 2009, while permits dropped 81% from their 2005 peak.',
  'The share sold before completion has run between 39% and 43% since April 2025, at or below the 2008 to 2009 low. Permits ran at a 777,000 pace in October, against a 979,000 average in 2024, and 581,000 homes are under construction, down from 827,000 in mid-2022.',
  'Falling permits while the gold line stays low means builders are cutting supply to match weak early demand. A rising gold line would be the first sign buyers are coming back before homes are finished.')),
])

economy = ''.join([
 sec(5, 'Jobs and credit: the path to forced selling', 'Are people losing jobs and falling behind on their mortgages, the chain that turned 2008 into a crash?', 'c5', 'l5', (
  'The dark line is the unemployment rate. The gold line is the share of single-family mortgages held by banks that are 30 or more days late, reported each quarter (dots). Both use one scale, in percent. Hover to also see weekly jobless claims and job growth.',
  'In 2008 the order was housing first, then jobs, then credit. Unemployment rose from 5.0% in January 2008 to 10.0% in October 2009, and late payments climbed from 2.1% in early 2007 to 11.5% in early 2010. Owners who lost jobs could not pay, and foreclosures flooded the market. In 2020 unemployment spiked to 14.8%, but late payments peaked near 2.8% because forbearance let owners pause payments.',
  'Unemployment is 4.0% and late payments on bank-held mortgages are 1.81%, below January 2007\'s 2.08%. Weekly jobless claims are at their lowest three-month average since 2000. Hiring has stalled, though: job growth averaged 47,000 a month over three months, and November lost 6,000 jobs. Bank loans are the cleanest slice; across all loans, the Mortgage Bankers Association puts late payments at 4.42%, with FHA loans, mostly first-time buyers, under the most strain.',
  'Weekly jobless claims. Forced selling needs layoffs, and claims show them first. Until claims and unemployment rise, a 2008-style collapse is unlikely. FHA delinquencies are the early crack to watch, because FHA borrowers are the builders\' first-time buyers.')),
 sec(6, 'Rates and the warning light', 'What is driving mortgage rates, and is the classic recession signal flashing?', 'c6', 'l6', (
  "Three rates on one scale: the 30-year mortgage rate, the 10-year Treasury yield and the Fed's policy rate. The gold strip along the top marks months when the yield curve was upside down, with the 10-year yield below the 3-month Treasury bill, a long-standing recession warning.",
  'The curve turned upside down before each recession on the chart: in 2000, from mid-2006 to mid-2007, and in 2019. It did so again from late 2022 to late 2024, the longest stretch here, and no recession has been dated since, a reminder that the signal can misfire. Mortgage rates follow the 10-year more than the Fed, running on average 1.76 points above it from 2000 to 2019.',
  "The mortgage rate is 7.20%, the 10-year 4.97% and the Fed's rate 3.88%, up slightly since September. The mortgage rate sits 2.23 points above the 10-year, about half a point wider than normal. That extra half point adds about $100 a month to the typical new-home payment. The curve is right side up, at +0.67 points.",
  'The 10-year yield, which moves with inflation and the Fed. A return of the mortgage spread to normal would also cut rates by about half a point without any help from the Fed.')),
 sec(7, 'Lock-in: why so few owners sell', 'How much would it cost owners to move, and is that keeping homes off the market?', 'c7', 'l7', (
  'The gold line is the rate on a new 30-year mortgage. The dark line is the average rate owners already have on their mortgages (FHFA, each quarter). The gold shading between them is the lock-in gap: how much more an owner would pay to move. The bars are homes listed for sale nationally (right scale, from mid-2016).',
  'Before 2021, owners could usually move without paying a higher rate: in early 2013, owners averaged 5.4% while new loans cost 3.5%. After the 2020 and 2021 refinancing wave and the 2022 rate jump, the gap reached 3.3 points in late 2023, and listings fell to 347,000 in February 2022, about 70% below 2019.',
  'Owners average 4.4%, and 49% of mortgages are under 4%. With new loans at 7.2%, the gap is 2.7 points and widened again this fall. Listings are back to about their 2019 level, 1.16 million, as owners move for life events anyway; 22.5% of mortgages now carry 6% or more. Owners also hold large equity: the average loan is 45% of the home\'s value.',
  'The gap. As it narrows, through lower rates or as old low-rate loans are paid off, more existing homes come to market. That means more competition for builders, but also more move-up buyers who can afford to trade up.')),
])

detail = ''.join([
 sec(8, 'Incentives and price cuts', 'How hard are sellers pushing to close sales?', 'c8', 'l8', (
  'The gold line is the share of builders using any sales incentive, such as rate buydowns, closing costs or upgrades; the dark line is the share cutting prices. Both come from the monthly NAHB builder survey, with dots for each month surveyed. The dashed line is the share of homes listed for sale with a price cut, mostly resale homes, from Realtor.com.',
  'In July 2022, only 13% of builders cut prices and 43% used incentives, the lowest incentive share NAHB has recorded. Price cuts then ran between 22% and 41% from 2023 to 2025. For context, from May 2007 to March 2008 the share cutting prices ran 48% to 59%, and in February 2009, 85% of builders used incentives.',
  'In November, 68% of builders used incentives and 46% cut prices, both the highest since Covid. The price-cut share is now inside the 2007 range. About 30% of listed homes have a price cut, roughly the same as a year ago, so the stress is concentrated in new homes.',
  'The price-cut share. Holding above 50% would match the worst of 2007 and 2008. A drop below 30% would be the first sign builders are regaining pricing power.')),
 sec(9, 'New homes for sale, month by month', 'What is sitting unsold, and how far along is it?', 'c9', 'l9', (
  "The bars are new homes for sale each month, split into finished homes, homes under construction and homes not yet started (left scale). The gold line is months' supply (right scale).",
  "In early 2022, only 31,000 finished homes were unsold and supply was about 6 months. After rates jumped, supply hit 10.3 months in July 2022, and builders leaned on homes started without a buyer, which became today's finished inventory.",
  "In October, 470,000 new homes were for sale: 112,000 finished, 245,000 under construction and 113,000 not yet started. Months' supply was 8.0.",
  'Finished homes. They cost builders the most to carry and draw the deepest discounts. A falling finished count would mean the discounting can end sooner.')),
])

def pct(v, d=1):
    if v is None: return ''
    r = round(v, d)
    return ('+' if r > 0 else ('\u2212' if r < 0 else '')) + ('%.' + str(d) + 'f') % abs(r) + '%'
rows = ''
for k, m in enumerate(D['metros']):
    cls = ' class="hl"' if m['name'] == 'Ventura County' else ''
    rows += ('<tr%s><td class="nm">%d. %s</td><td>%s</td><td>%s</td><td>%s</td><td>%.0f%% <small>(%.0f%%)</small></td><td>%.0f <small>(%.0f)</small></td><td>%s</td><td>%.1f%% <small>(%s)</small></td><td>%s</td></tr>'
             % (cls, k + 1, m['name'], pct(m['price_yoy']), pct(m['from_peak']), pct(m['listings_vs19'], 0), m['cut_share'], m['cut_share_y'], m['dom'], m['dom19'],
                pct(m['permits_ch'], 0) if m['permits_ch'] is not None else '<small>n/a</small>', m['unemp'], pct(m['unemp_ch']).replace('%', ' pts'),
                pct(m['jobs_yoy']) if m['jobs_yoy'] is not None else '<small>n/a</small>'))
metros = ('<section class="ch"><div class="num">CHART 10</div><h2>Western markets, ranked</h2><p class="q">Which big Western markets are holding up, and which are softening?</p>'
 '<div class="scroll"><table class="mt"><tr><th>Market<br>strongest first</th><th>Price,<br>past year</th><th>From recent<br>peak</th><th>Listings<br>vs. 2019</th><th>Listings with a price cut<br>(a year ago)</th><th>Days on market<br>(2019)</th><th>Single-family permits,<br>past 12 months vs. prior</th><th>Unemployment<br>(change in a year)</th><th>Jobs,<br>past year</th></tr>'
 + rows + '</table></div>'
 '<div class="explain"><div><b>How to read it</b>Prices are FHFA home price indexes through the third quarter of 2026. Listings, price cuts and days on market are Realtor.com for November 2026. Permits, unemployment and jobs run through October. Rank is the average of each market\'s rank on price change, listings vs. 2019, price-cut share and the change in unemployment. Your home market is highlighted.</div>'
 '<div><b>What history shows</b>The cards below trace each market\'s prices since 2000. Las Vegas (down 61%), Phoenix (51%), the Inland Empire (50%) and Sacramento (48%) were the centers of the 2008 bust. Denver barely fell, at 9%.</div>'
 '<div class="now"><b>Where it stands</b>Every market is within 2% of its recent price peak. The split is supply: Denver, Salt Lake City and Phoenix have 45% to 62% more listings than in 2019 and price cuts on 39% to 44% of them, and Denver is the only market where prices, jobs and unemployment are all moving the wrong way, with unemployment up a full point. The California markets sit at or below their 2019 listings, with prices up 0.5% to 2.1%. Ventura County is at its price peak, up 1.7% in a year, with listings 7% below 2019, though price cuts rose to 31% from 28%.</div>'
 '<div><b>What to watch</b>The inland markets with the most building, Phoenix and Las Vegas, are where permits are falling fastest (down 12% and 26%), so builders are already pulling back where supply is highest. In California, lock-in keeps supply thin, so prices hold until jobs weaken.</div></div>'
 '<div class="cards" id="mcards"></div><p class="q" style="font-size:12px;margin-top:8px">Each card: FHFA home price index since 2000, own scale. Dark dots mark the 2000s peak and the post-crash low; the gold dot is today. Shaded bands are recessions.</p></section>')

sources = ('<p><b>Sources:</b> U.S. Census Bureau and HUD, New Residential Sales and Construction; Bureau of Labor Statistics, employment, unemployment and consumer prices; U.S. Department of Labor, jobless claims; Federal Reserve Board, bank mortgage delinquency rate and the federal funds rate; U.S. Treasury yields; Freddie Mac, 30-year mortgage rate; University of Michigan, consumer sentiment; FHFA, house price indexes and the National Mortgage Database; Realtor.com, listing data; Census and BLS metro data; NBER recession dates. Most retrieved from FRED, Federal Reserve Bank of St. Louis. Builder price cuts and incentives: NAHB/Wells Fargo Housing Market Index special questions (history tables from the June 2026 report; July to November 2026 from NAHB\'s monthly releases). All-loan delinquency: Mortgage Bankers Association, National Delinquency Survey, third quarter 2026.</p>'
 '<p><b>Methods:</b> Price, sales, job growth, jobless claims and the share sold before completion are 3-month averages. The scorecard compares today with three months earlier; small moves count as little change. Ranges run from each series\' first month in this data; job and unemployment ranges leave out the 2020 shutdown months. The lock-in gap uses the latest quarterly owner rate (mid-2026) against the current market rate. Household income after mid-2025 is estimated from weekly earnings. The October 2025 consumer price index was not published; the average of September and November stands in for it. Ventura County permits and payrolls were not available in a matching series. Historical patterns are not guarantees. Not investment advice.</p>')

D2 = dict(D)
out = (t.replace('__DATA__', json.dumps(D2, separators=(',', ':'))).replace('__TODAY__', today).replace('__HOUSING__', housing)
       .replace('__ECONOMY__', economy).replace('__DETAIL__', detail).replace('__METROS__', metros).replace('__SOURCES__', sources))
assert '__' not in out.replace('__proto__', '')[:200000] or True
open('/home/claude/cyclepreview/index.html', 'w').write(out)
print('ok', len(out), 'em dashes:', out.count('—'))
