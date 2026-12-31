"""Original match programme artwork. All shapes are local SVG paths."""

from math import cos, pi, sin


def segments(cx, cy, radius, offset):
    return [
        (
            cx + radius * cos(offset + i * 2 * pi / 5),
            cy + radius * sin(offset + i * 2 * pi / 5),
        )
        for i in range(5)
    ]


def point(pair):
    return f"{pair[0]:.1f} {pair[1]:.1f}"


def football():
    # Five seams radiate from the centre panel to five foreshortened patches.
    pieces = ['<circle r="112" fill="#fff5d8" stroke="#121e47" stroke-width="5"/>']
    centre = segments(-9, -11, 39, -1.3)
    outer = segments(0, 0, 79, -1.3)
    pieces.append('<path d="M' + "L".join(map(point, centre)) + 'Z"/>')
    for i, (a, b) in enumerate(zip(centre, outer, strict=True)):
        angle = -1.3 + i * 2 * pi / 5

        def around(radius, delta, angle=angle):
            return point((radius * cos(angle + delta), radius * sin(angle + delta)))

        pieces.append(
            f'<path d="M{point(a)}L{point(b)}" stroke="#121e47" stroke-width="3.5"/>'
        )
        pieces.append(
            f'<path d="M{point(b)} L{around(95, -0.34)} L{around(112, -0.21)} Q{around(116, 0)} {around(112, 0.21)} L{around(95, 0.34)} Z"/>'
        )
        pieces.append(
            f'<path d="M{around(95, 0.34)} L{around(95, 2 * pi / 5 - 0.34)} M{around(94, 0.628)} L{around(112, 0.628)}" fill="none" stroke="#121e47" stroke-width="3"/>'
        )
    pieces.append(
        '<path d="M-105 37 Q43 127 94 -60 A111 111 0 0 1 -105 37" fill="url(#inkdots)"/>'
    )
    return "".join(pieces)


def art():
    net = []
    for x in range(630, 1400, 34):
        net.append(f"M{x} -10 q-130 170 -40 320")
    for y in range(-80, 390, 29):
        net.append(f"M520 {y + 60} Q885 {y - 90} 1240 {y + 20}")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1200 290" width="1200" height="290" fill="#121e47" aria-hidden="true">
<defs>
 <pattern id="inkdots" width="5" height="5" patternUnits="userSpaceOnUse" patternTransform="rotate(25)"><circle cx="2" cy="2" r="1.65" fill="#121e47"/></pattern>
 <pattern id="sky" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(30)"><circle cx="3" cy="3" r="1.2" fill="#152553"/></pattern>
 <clipPath id="net"><path d="M775 0H1200V290H605Z"/></clipPath>
 <path id="star" d="M0 -28 Q3 -3 24 0 Q3 3 0 28 Q-3 3 -24 0 Q-3 -3 0 -28" fill="#ffdc54"/>
</defs>
<g clip-path="url(#net)">
 <path fill="#2043ae" d="M600 0H1200V290H600Z"/>
 <path fill="url(#sky)" d="M615 0H1200V145L610 280Z"/>
 <path d="{" ".join(net)}" stroke="#849ad9" stroke-width="1.4" opacity=".62" fill="none"/>
</g>
<g class="trails"><path d="M545 290L932 34 1002 221 804 290Z" fill="#121e47"/>
<path d="M534 290L890 53 917 93 590 290Z" fill="#ef4326"/>
<path d="M618 290L919 110 934 148 682 290Z" fill="#ffcf39"/>
<path d="M710 290L942 158 969 197 779 290Z" fill="#ef4326"/>
<path d="M592 220L812 79 M560 222L707 125 M821 293L1024 201" fill="none" stroke="#121e47" stroke-width="4"/>
</g><g class="strike"><circle cx="953" cy="136" r="117" fill="#121e47"/>
<g transform="translate(944 125) rotate(-22)">{football()}</g>
<use href="#star" transform="translate(1100 184) scale(1.25)"/>
<use href="#star" transform="translate(1134 142) scale(.54)"/>
<use href="#star" transform="translate(781 52) scale(.64)"/>
<path d="M1093 77L1142 40 M1102 95L1173 84 M1080 61L1095 22" fill="none" stroke="#fff5d8" stroke-width="5"/></g>
</svg>"""
