; Subtitles of the Mini Drama, by the position of the CD track. Stands in the unused second half of screen $A0 (09-drama.py).
.setcpu "huc6280"
.export begin, poll

PAIRS = $B000                   ; loaded from the disc: the two bytes of each pair code from 80 on
CUES  = $B100                   ; and the cues: minute, second, frame (BCD), text in letters and pair codes, 00; minute FF ends it
ptr   = $0E                     ; the print pointer: free while nothing is printed

.segment "CODE"
begin:  phx
        phy
        lda #<file
        sta $F8
        lda #>file
        sta $F9
        stz $FA
        lda #>PAIRS
        sta $FB
        jsr $3F8B               ; whole sectors to $FA/$FB
        stz next
        lda #>CUES
        sta next+1
        stz shown
        ply
        plx
        lda $4204               ; as $3FF6 does it: no music wanted
        bne @off
        cla
        jsr $E02D
@seek:  jsr track
        jsr $E015               ; CD_SEARCH
        tax
        bne @seek
        jsr track
        lda #$22
        sta $FC
        lda #$83                ; not $82 (busy until the end) as in $3FF6: a question for the position would end that
        sta $FF
        jsr $E012               ; CD_PLAY
        tax
        bne @seek
@off:   rts
track:  lda #$80
        sta $FB
        lda #$21
        sta $F8
        rts

; In the place of `jsr CD_STAT` in the loop that waits for the end of the track: 0 when it is over.
poll:   lda #<now
        sta $FA
        lda #>now
        sta $FB
        jsr $E01E               ; CD_SUBQ: state, control, track, index, minute, second, frame of the track
        lda now
        bne @over
        lda now+2
        cmp #$21
        bne @out
        lda next
        sta ptr
        lda next+1
        sta ptr+1
        cly
@cmp:   lda now+4,y
        cmp (ptr),y
        bcc @out
        bne @due
        iny
        cpy #3
        bne @cmp
@due:   jsr show
@out:   lda #1
        rts
@over:  cla
        rts

show:   clc
        lda ptr
        adc #3
        sta ptr
        bcc :+
        inc ptr+1
:       clx
@next:  lda (ptr)
        inc ptr
        bne :+
        inc ptr+1
:       cmp #0
        beq @end
        jsr put
        bra @next
@end:   stz text,x
        lda ptr
        sta next
        lda ptr+1
        sta next+1
        lda shown
        beq :+
        jsr $3EFE               ; what the window covered comes back
        jsr $3EAE
        stz shown
:       lda text
        beq @none
        inc shown
        tii box, $2043, 4       ; as $4D63 opens a numbered window: what is under it is kept, then the frame
        jsr $3EAA
        jsr $3EFA
        lda #<box
        sta $F8
        lda #>box
        sta $F9
        jsr $3F42
        lda #<text
        sta $0E
        lda #>text
        sta $0F
        lda $4209               ; the speed of the text: at once
        pha
        stz $4209
        jsr $341C
        pla
        sta $4209
@none:  rts

; Letter or pair code A to text,x
put:    cmp #$80
        bcs :+
        sta text,x
        inx
        rts
:       phy
        and #$7F
        asl a
        tay
        lda PAIRS,y
        phy
        jsr put
        ply
        lda PAIRS+1,y
        jsr put
        ply
        rts

box:    .byte 1, 23, 38, 5, 0, 0, 0, 0, 1
file:   .byte <SECTOR, >SECTOR, ^SECTOR, <SECTORS
now:    .res 10
next:   .res 2
shown:  .byte 0
text:   .res 112
.import SECTOR, SECTORS
