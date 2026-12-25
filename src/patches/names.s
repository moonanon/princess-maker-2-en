; Name entry with Latin letters: the same code in both games, over the cases for the kana voicing marks, which are gone.
;   pick : after `tay` where the voicing marks were looked for: a cell without a letter types nothing
;   pos  : replaces slot x 12 (or 14) px: $FC/$FD = the width of the letters typed before slot A
; TYPED the typed cells (one byte each), CELLS the characters of the 60 cells, WIDE their widths, LOOP the key loop, KEEP what follows.
.setcpu "huc6280"
.import TYPED, CELLS, WIDE, LOOP, KEEP
.segment "CODE"
pick:   asl a
        tax
        lda CELLS,x
        bne :+
        jmp LOOP
:       tya
        jmp KEEP
pos:    sta $FA
        stz $FC
        stz $FD
        clx
next:   cpx $FA
        beq done
        ldy TYPED,x
        lda WIDE,y
        clc
        adc $FC
        sta $FC
        inx
        bra next
done:   rts
.ifdef MODE1
; PM2 draws a typed character through the text library, which takes a single byte in font mode 1: ($F9 first byte, $F8 second)
.import latin
type:   lda $F9
        cmp #$82
        bne wide
        lda $F8
        jsr latin
        bcc wide
        sta $F8
        sta $F9
        ldx $3894
        phx
        ldx #1
        jsr $37EB
        jsr $3EB2
        plx
        jmp $37EB
wide:   jmp $3EB2
.export type
.endif
.export pick, pos
