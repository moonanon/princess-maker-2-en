; Variable-width Latin text for the single-byte (mode 1) glyph path, and codes for stored text.
;
; The text library (bank $86 at $6000) draws a single-byte character from an 8x12 table (CPU $77BB, 12 rows of one byte,
; indexed by char - $20; src/font/en-vwf.png) and the string loop in the kernel ($3422) then advances by $3895 pixels.
; Fixed 8 px for every letter is what the original did; here the advance comes from WTAB (one width per glyph, built from
; the font). Styles ($3892): 1 bold, which 01-vwf.py turns off, 2 drop shadow, 3 outline.
;
;   draw  : the `jmp $7210` ending the mode-1 glyph fetch jumps here: it sets $3895 from WTAB.
;   mwidth: the kernel's centring routine ($383D, counted characters x $3895) is rewritten to call this through the text
;           library's bank: it walks the string and sums real pixel widths into $FC/$FD (Japanese characters cost
;           the advance of their font mode).
;   hook  : replaces `jsr $37D8` (is it a two-byte character?) at $343A. A0-DB and F0-FC xx stand for a piece of text
;           kept on the Arcade Card (tools/text/pairs.py): `take` copies it to `piece` and the loop prints that as it prints a name. Full-width letters (typed names) become single bytes.
;   word  : replaces `sta $3891` at $342E, where every byte of a string passes. Where a word begins it is measured, names, numbers and
;           pair codes with it, and a new row started if it does not fit, wherever the pen stands. A piece printed after another
;           without a space between them belongs to the same word and is not measured. The build keeps spaces out of the pair codes.
;   check : the engine's own edge test, at the start of a string and after each character. It now breaks a row only before a two-byte
;           character that does not fit, and in the 8x8 font, as before. The same test after each code ($358E) was a third copy.
;   place : the fetch's own sum for the address of a glyph, made shorter; the room it leaves holds `thin`.
;   thin  : a phrase of lead F1 is printed in narrow letters, whose shapes are on the card too (labels and stats only): `take` notes
;           the lead, `draw` puts the narrow shape over the normal one, `back` ends it.
;   hud   : the converter of a typed name for the HUD ($4DEA) only knew kana; now it knows full-width letters.
; Where: the 5 patch glyphs for rare kanji at $7C3B and the glyphs of 7B-7F in the library (not the zeros at $7F7C: variables of the
; gauge bars, $7E65); in the kernel the
; test for half-width voicing marks ($3712), the old edge test with its rules for Japanese punctuation ($3723-$3836) and the copies
; of that test ($348B, $3591, $35FB); at $4E28 the kana cases of the converter.
.setcpu "huc6280"
.importzp PAIRS, STOREMID, STOREHI, NARROWMID
card   = $1A30                  ; port 3 of the Arcade Card, which the game sets to step by one and never uses
LONGEST = 47                    ; tools/text/pairs.py

.segment "LIBC"
stored: ldx #$EF                ; the width of the code A at ($0E)
        cmp #$A0+PAIRS
        bcc @one
        cmp #$F0
        bcc @wide
        tax
        phy
        ldy #1
        lda ($0E),y
        ply
@one:   jsr seek
        jmp add
@wide:  jmp wide

draw:   ldx $76C1
        lda #8
        cpx #$7B
        bcs :+
        ldy narrow
        cpy #$F1
        beq @thin
        lda wtab-$20,x
:       sta $3895
        rts
@thin:  jsr thin
        bra :-

.segment "LIBA"
wtab:   .res 91
mwidth: stz $FC
        stz $FD
loop:   jsr $36D8               ; skip control codes and their operands
        lda ($0E)
        beq done
        cmp #$A0
        bcs @code
        cmp #$7B
        bcs wide
        tax
        lda wtab-$20,x
        bra add
@code:  jmp stored
wide:   ldx $3894               ; not $3895: that is still the advance of the last Latin letter
        cpx #2
        bcs :+
        ldx #2                  ; the loop switches to mode 2 for a two-byte character
:       lda $38A4,x
add:    clc
        adc $FC
        sta $FC
        bcc eat
        inc $FD
eat:    jsr $37CA               ; consume one character (one or two bytes)
        bra loop
done:   rts
thin2:  sta card+2              ; the rest of `thin`: no room there
        lda card
        pha
        clx
        jmp thin3

; The mode-1 glyph fetch from $7137: ($F8) = $77BB + 12 * (character - $20), $FA = 12 rows, then on at $7178.
.segment "FETCH"
place:  lda $F8
        sec
        sbc #$20
        bpl :+
        sbc #$60                ; half-width kana, A0 on: the HUD's names use them
:       sta $F8
        stz $F9
        asl a
        adc $F8
        rol $F9
        asl a
        rol $F9
        asl a
        rol $F9
        adc #$BB
        sta $F8
        lda $F9
        adc #$77
        sta $F9
        lda #12
        sta $FA
        jmp $7178
; Letter X in narrow letters over the rows at $80 (the first is blank): 16 bytes each on the card, the width and 11 rows. A: its width.
thin:   txa
        sec
        sbc #$20
        tax
        lsr a
        lsr a
        lsr a
        lsr a
        clc
        adc #NARROWMID
        sta card+3              ; card+4 is as `take` left it
        txa
        asl a
        asl a
        asl a
        asl a
        jmp thin2

.segment "KERNA"                ; $3712
hook:   cmp #$82
        bne :+++
        lda ($0E)
        jsr latin
        bcs :+
        lda #$82
        bra :+++
:       inc $0E
        bne :+
        inc $0F
:       sta $F9
        sta $3891
        clc                     ; a single byte
        rts
:       cmp #$A0
        bcc orig
        ldx #$EF
        cmp #$A0+PAIRS
        bcc :+
        cmp #$F0
        bcc orig
        sta start               ; the text may hold several words
        tax
        lda ($0E)
        inc $0E
        bne :+
        inc $0F
:       jsr take
        plx                     ; not back to $343D
        plx
        lda $0F
        pha
        lda $0E
        pha
        lda #<piece
        sta $0E
        lda #>piece
        sta $0F
        jsr $3422
        jmp back
orig:   jmp $37D8

; A: the byte just read, given back; ($0E) is past it. $FC: the room left in the row.
word:   sta $3891
        cmp #$21
        bcs seen
        cmp #$1D                ; padding
        beq wdone
        bcs sep
        cmp #$18
        bcs seen                ; a name or number
sep:    sta start
wdone:  rts
seen:   ldx start
        beq wdone
        stz start
        pha
        jsr $361A               ; $F8/$F9: the right side
        sec
        lda $F8
        sbc $50
        sta $FC
        lda $F9
        sbc $51
        bmi newrow
        bne fits
        cly
        pla
        pha
next:   cmp #$21
        bcc code
        cmp #$7B
        bcc letter
        cmp #$A0
        bcc fits
        cmp #$A0+PAIRS
        bcs fits
letter: jsr adv
taken:  bcc newrow
        lda ($0E),y
        iny
        bra next
code:   cmp #$18
        bcc fits
        cmp #$1D
        bcs fits
        cmp #$1A
        bcc num
        jmp name
num:    jmp number
newrow: jsr $3667               ; nothing if the pen is at the left already
fits:   pla
        rts
start:  .byte 0                 ; not 0: the next character begins a word

.segment "KERND"                ; $348B
check:  lda $3894
        beq :+                  ; the 8x8 font
        lda ($0E)
        jsr $37D8
        bcc :++
:       jsr $361A               ; right side in $F8/$F9, pen after one more character in $FA/$FB
        lda $F8
        cmp $FA
        lda $F9
        sbc $FB
        bcs :+
        jmp $3647
:       rts

.segment "KERNE"                ; $3591
name:   phy                     ; daughter 1A, father 1B, another name or item 1C
        ldy #$42
        ldx #$1C
        cmp #$1B
        beq :+
        ldx #$0B
        bcc :+
        ldx $3897
        ldy $3898
:       stx $F8
        sty $F9
        cly
        jmp letters

.segment "KERNF"                ; $35FB
adv:    cmp #$A0                ; take letter or code A off the room; carry clear: it does not fit
        bcc :+
        jmp stow
:       tax
        tma #$08
        pha
        lda #$86
        tam #$08
        lda wtab-$20,x
        sta $FD
        pla
        tam #$08
take2:  lda $FC
        sec
        sbc $FD
        sta $FC
        rts

.segment "KERNC"                ; $37FB
back:   stz narrow
        pla
        sta $0E
        pla
        sta $0F
        jmp $358E
number: asl a                   ; 18, 19: the numbers at $3899 and $389B: three digits of 6 px, or five
        tax
        lda $389A-$30,x
        beq :+
        lda #12
:       clc
        adc #18
        sta $FD
        jsr take2
        jmp taken
; Second byte A of an 82 xx character -> carry set and the ASCII letter, if it is a full-width letter.
latin:  cmp #$60
        bcc no
        cmp #$80               ; 7A-7F: marks in typed names, 5B-60 in the font
        bcc upper
        cmp #$81
        bcc no
        cmp #$9B
        bcs no
        sbc #$1F                ; carry clear: 81 -> 61
        sec
        rts
upper:  sbc #$1E                ; carry clear: 60 -> 41
        sec
        rts
no:     clc
        rts

.segment "HUD"                  ; $4E28: A = second byte, X = first byte of a character of the name
hud:    cpx #$82
        bne skip
        jsr latin
        bcc skip
        sta ($F8)
        inc $F8
        bne skip
        inc $F9
skip:   jmp $4E12
.segment "BANK80"               ; $4E40: the ending keeps palettes at $4E00-$4E3F, so only what the HUD needs may stand there
stow:   ldx #$EF
        jsr seek
        sta $FD
        jmp take2
; The stored text of code A after lead byte X (EF: a code of one byte). seek: its width in A, the port at its first letter.
seek:   asl a
        sta card+2
        txa
        rol a                   ; carry set: a lead has bit 7
        adc #<(STOREMID-$DF)
        sta card+3
        lda #STOREHI
        sta card+4
        lda card                ; the place is kept halved: 17 bits, two banks
        asl a
        tax
        lda card
        rol a
        stx card+2
        sta card+3
        bcc :+
        inc card+4
:       lda card
        rts
take:   stx narrow
        jsr seek
        clx
:       lda card
        sta piece,x
        beq :+
        inx
        cpx #LONGEST
        bne :-                  ; the last byte of `piece` is never written: always 0
:       rts
thin3:  lda card
        sta $82,x
        inx
        inx
        cpx #22
        bne thin3
        pla
        rts
; The letters of the name at ($F8), then back to the string; carry clear: no room.
letters:lda ($F8),y
        beq @end
        iny
        cmp #$82
        bne @one
        lda ($F8),y
        iny
        jsr latin
        bcc @stop
@one:   cmp #$21
        bcc @stop
        cmp #$7B
        bcc @add
        cmp #$A0
        bcc @stop
        cmp #$A0+PAIRS
        bcs @stop
@add:   jsr adv
        bcs letters
@end:   ply
        jmp taken
@stop:  ply
        jmp fits

narrow: .byte 0                 ; the lead byte of the phrase being printed
piece:  .res LONGEST+1

.export latin, mwidth, draw, wtab, hook, word, check, start, piece
