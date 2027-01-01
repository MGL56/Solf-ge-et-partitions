\version "2.24.0"
% Greensleeves. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  a4 | c'2 d'4 | e'4. f'8 e'4 | d'2 b4 | g4. a8 b4 | c'2 a4 | a4. gis8 a4 | b2 gis4 |
  e2 a4 | c'2 d'4 | e'4. f'8 e'4 | d'2 b4 | g4. a8 b4 | c'4. b8 a4 | gis4. fis8 gis4 |
  a2. | a2. | g'2. | g'4. fis'8 e'4 | d'2 b4 | g4. a8 b4 | c'2 a4 | a4. gis8 a4 |
  b2 gis4 | e2. | g'2. | g'4. fis'8 e'4 | d'2 b4 | g4. a8 b4 | c'4. b8 a4 |
  gis4. fis8 gis4 | a2. ~ | a2 |
}
gauche = {
  r4 | a,4 e a | a, e a | g, d g | g, d g | a, e a | a, e a | e b e | e b e | a, e a |
  a, e a | g, d g | g, d g | a, e a | e b e | a, e a | a,2. | c4 g c' | c g c' | g, d g |
  g, d g | a, e a | a, e a | e b e | e2. | c4 g c' | c g c' | g, d g | g, d g | a, e a |
  e b e | a, e a | a,2 |
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key a \minor \time 3/4 \partial 4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key a \minor \time 3/4 \partial 4 \gauche \bar "|." }
  >>
  \layout { }
}
