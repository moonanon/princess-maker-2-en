; The final report's name and the staff roll, centred by their real width. The original counted characters two bytes at a time, times 12 px.
; $3837 centres what stands in the string itself; the names of codes 1A and 1B are measured here, and half their width taken off the pen.
.setcpu "huc6280"
.import latin, wtab
.segment "CODE"
centre: jsr $3837
        stz sum
        cly
scan:   lda ($0E),y
        beq done
        iny
        cmp #$F0                ; stored text: its second byte may be anything
        bcc :+
        iny
        bra scan
:       ldx #$0B                ; $420B: hers
        cmp #$1A
        beq name
        ldx #$1C                ; $421C: her father's
        cmp #$1B
        bne scan
name:   stx $F8
        lda #$42
        sta $F9
        phy
        cly
next:   lda ($F8),y
        beq last
        iny
        cmp #$82
        bne single
        lda ($F8),y
        iny
        jsr latin
        bcs single
        lda #12
        bra add
single: tax
        tma #$08
        pha
        lda #$86
        tam #$08
        lda wtab-$20,x
        sta $FA
        pla
        tam #$08
        lda $FA
add:    clc
        adc sum
        sta sum
        bra next
last:   ply
        bra scan
done:   lsr sum
        sec
        lda $50
        sbc sum
        sta $50
        bcs :+
        dec $51
:       rts
sum:    .byte 0
.export centre
