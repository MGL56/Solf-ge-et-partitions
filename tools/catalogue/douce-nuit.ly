\version "2.24.0"
% Douce nuit, sainte nuit. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  g4. a8 g4 | e2. | g4. a8 g4 | e2. | d'2 d'4 | b2. | c'2 c'4 | g2. | a2 a4 | c'4. b8 a4 |
  g4. a8 g4 | e2. | a2 a4 | c'4. b8 a4 | g4. a8 g4 | e2. | d'2 d'4 | f'4. d'8 b4 | c'2. |
  e'2. | c'4 g e | g4. f8 d4 | c2. ~ | c2. |
}
gauche = {
  c2. | c | c | c | g | g | c | c | f | f | c | c | f | f | c | c | g | g | c | c | c |
  g | c ~ | c |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key c \major \time 3/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key c \major \time 3/4 \gauche \bar "|." }
  >>
  \layout { }
}
