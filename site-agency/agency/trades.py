"""Industry playbooks: palette, copy angles, default services and FAQs per trade.

Copy is written for conversion: outcome-first headline, risk reversal, social proof,
one clear call to action (call or request a quote).
"""

TRADES = {
    "roofing": {
        "label": "Roofing", "accent": "#C2410C", "deep": "#1C1917",
        "headline": "Roofs done right the first time in {city}",
        "sub": "Repairs, replacements and storm-damage inspections from a local crew that shows up when promised.",
        "services": [("Roof replacement", "Full tear-off and install with clean-up and a workmanship warranty."),
                     ("Leak & storm repair", "Fast diagnosis and repair before water damage spreads."),
                     ("Free inspections", "Photo report of your roof's condition, with no pressure."),
                     ("Gutters & flashing", "Seamless gutters and flashing that move water away from your home.")],
        "faq": [("Do you give free estimates?", "Yes. We inspect, photograph and give a written quote at no cost."),
                ("Can you help with insurance claims?", "We document damage and can meet your adjuster on site."),
                ("How long does a replacement take?", "Most homes are finished in one to two days, weather permitting.")],
    },
    "plumbing": {
        "label": "Plumbing", "accent": "#0369A1", "deep": "#0C1A2B",
        "headline": "Fast, honest plumbing in {city}",
        "sub": "Leaks, clogs, water heaters and repipes, with upfront pricing before any work starts.",
        "services": [("Emergency repairs", "Burst pipes and serious leaks handled quickly."),
                     ("Drain cleaning", "Clogged sinks, tubs and main lines cleared properly."),
                     ("Water heaters", "Repair and replacement, tank and tankless."),
                     ("Fixtures & repipes", "Faucets, toilets and full repipes done to code.")],
        "faq": [("Do you charge for estimates?", "We give clear upfront pricing before we start any job."),
                ("Are you licensed and insured?", "Yes. Ask us for proof any time."),
                ("Do you do same-day service?", "Usually, yes. Call and we'll give you the next available slot.")],
    },
    "hvac": {
        "label": "Heating & Cooling", "accent": "#0E7490", "deep": "#0B1F24",
        "headline": "Stay comfortable all year in {city}",
        "sub": "AC and furnace repair, installs and tune-ups from technicians who explain before they fix.",
        "services": [("AC repair", "Diagnosis and repair for all major brands."),
                     ("Furnace & heat pumps", "Heating repair and replacement before the cold hits."),
                     ("New installs", "Right-sized systems with clear options and pricing."),
                     ("Maintenance plans", "Seasonal tune-ups that prevent breakdowns.")],
        "faq": [("Which brands do you service?", "All major brands of AC, furnace and heat pump."),
                ("Do you offer financing?", "Ask us about the options available for new systems."),
                ("How often should I get a tune-up?", "Once a year for heating and once for cooling.")],
    },
    "cleaning": {
        "label": "Cleaning", "accent": "#0F766E", "deep": "#0D2422",
        "headline": "Come home to a spotless space in {city}",
        "sub": "Reliable, vetted cleaners for homes and offices, on your schedule.",
        "services": [("Recurring cleaning", "Weekly, bi-weekly or monthly visits."),
                     ("Deep cleaning", "Top-to-bottom detail work for a fresh start."),
                     ("Move-in / move-out", "Get your deposit back, or start fresh in a new place."),
                     ("Office cleaning", "After-hours cleaning for small businesses.")],
        "faq": [("Do I need to be home?", "No. Many clients give us a key or door code."),
                ("Do you bring supplies?", "Yes, everything we need is included."),
                ("What if I'm not happy?", "Tell us within 24 hours and we'll re-clean the area for free.")],
    },
    "landscaping": {
        "label": "Landscaping", "accent": "#3F7D20", "deep": "#14200E",
        "headline": "The best-looking yard on the block in {city}",
        "sub": "Lawn care, design and clean-ups from a local crew that takes pride in the details.",
        "services": [("Lawn maintenance", "Mowing, edging and trimming on a set schedule."),
                     ("Landscape design", "Planting beds, mulch and hardscape that fit your home."),
                     ("Seasonal clean-ups", "Spring and fall clean-ups, leaves and debris hauled away."),
                     ("Irrigation", "Sprinkler installs, repairs and seasonal start-ups.")],
        "faq": [("Do you offer weekly service?", "Yes, weekly or bi-weekly plans through the season."),
                ("Are estimates free?", "Yes. We walk the property and quote on the spot."),
                ("Do you haul away debris?", "Always. We leave your property clean.")],
    },
    "barber": {
        "label": "Barbershop", "accent": "#B45309", "deep": "#1A1410",
        "headline": "Sharp cuts, no waiting, in {city}",
        "sub": "Classic and modern cuts, fades and beard work from barbers who know their craft.",
        "services": [("Haircuts", "Classic, modern, scissor and clipper cuts."),
                     ("Fades", "Skin, low, mid and high fades, done clean."),
                     ("Beard trims", "Shape-ups, line-ups and hot towel finishes."),
                     ("Kids' cuts", "Patient barbers, sharp results.")],
        "faq": [("Do you take walk-ins?", "Yes, though booking ahead guarantees your spot."),
                ("How do I book?", "Call us or use the booking link."),
                ("Which payments do you accept?", "Cash and all major cards.")],
    },
    "auto_repair": {
        "label": "Auto Repair", "accent": "#B91C1C", "deep": "#1A0F0F",
        "headline": "Honest auto repair in {city}",
        "sub": "Diagnostics, brakes, maintenance and repairs, with your approval before every job.",
        "services": [("Diagnostics", "Check-engine lights and electrical issues traced properly."),
                     ("Brakes & suspension", "Pads, rotors, shocks and struts."),
                     ("Maintenance", "Oil changes, fluids and factory-schedule service."),
                     ("Engine & transmission", "Repairs explained in plain language.")],
        "faq": [("Do you work on all makes?", "Yes, domestic and import."),
                ("Will you call before doing extra work?", "Always. Nothing is done without your approval."),
                ("Do you warranty repairs?", "Yes. Ask about the warranty on your repair.")],
    },
    "electrician": {
        "label": "Electrical", "accent": "#A16207", "deep": "#17150C",
        "headline": "Safe, code-compliant electrical work in {city}",
        "sub": "Panel upgrades, wiring, lighting and EV chargers from licensed electricians.",
        "services": [("Panel upgrades", "Modern panels sized for today's homes."),
                     ("Wiring & repairs", "Outlets, circuits and troubleshooting."),
                     ("Lighting", "Interior, exterior and recessed lighting installs."),
                     ("EV chargers", "Level 2 charger installs, permitted and inspected.")],
        "faq": [("Are you licensed?", "Yes, licensed and insured. Ask for proof any time."),
                ("Do you pull permits?", "Yes, for every job that requires one."),
                ("Do you handle emergencies?", "Call us. We prioritize safety issues.")],
    },
}

DEFAULT = {
    "label": "Local Services", "accent": "#4338CA", "deep": "#141327",
    "headline": "Trusted local service in {city}",
    "sub": "Quality work, fair prices and people who answer the phone.",
    "services": [("Service one", "Describe your core service."), ("Service two", "Describe your second service."),
                 ("Service three", "Describe your third service."), ("Free estimates", "Clear pricing before we start.")],
    "faq": [("Do you give free estimates?", "Yes, just call or send a request."),
            ("What areas do you serve?", "{city} and the surrounding area."),
            ("Are you insured?", "Yes, fully insured.")],
}


def get(trade: str) -> dict:
    key = (trade or "").lower().strip().replace(" ", "_").replace("-", "_")
    aliases = {"roofer": "roofing", "plumber": "plumbing", "cleaner": "cleaning", "cleaning_service": "cleaning",
               "landscaper": "landscaping", "lawn_care": "landscaping", "barbershop": "barber",
               "barber_shop": "barber", "mechanic": "auto_repair", "auto": "auto_repair",
               "electrical": "electrician", "heating": "hvac", "air_conditioning": "hvac"}
    return TRADES.get(aliases.get(key, key), DEFAULT)
