\version "2.24.0"
% Korobeïniki, air russe. Arrangement pour débuter, écrit pour l'appli.
droite = \transpose c c' {
  \repeat unfold 2 { e'4 b8 c' d'4 c'8 b | a4 a8 c' e'4 d'8 c' | b4. c'8 d'4 e' |
  c' a a2 | r8 d'4 f'8 a'4 g'8 f' | e'4. c'8 e'4 d'8 c' | b4 b8 c' d'4 e' | c' a a2 | }
}
gauche = {
  \repeat unfold 2 { e4 b e b | a, e a, e | e b e b | a, e a, e | d a d a | c g c g |
  e b e b | a, e a,2 | }
}
\score {
  \new PianoStaff <<
    \new Staff = "droite" { \clef treble \key a \minor \time 4/4 \droite \bar "|." }
    \new Staff = "gauche" { \clef bass \key a \minor \time 4/4 \gauche \bar "|." }
  >>
  \layout { }
}
