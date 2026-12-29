;*****************************************************************
; 	Use items while standing in doorways
;*****************************************************************
; The original game refuses Y items while Link stands in an
; indoor doorway ($6C non-zero). Every item routine in bank $07
; starts with "LDA $6C : BNE exit"; this patch removes that check.
; The next instruction at every site reloads A or calls
; TestYButton, so blanking the 4 bytes is safe.
;
; In a doorway the Cane of Somaria's block spawns on top of Link,
; the same as when he faces a wall anywhere else.

macro doorway_ok(addr)
org <addr>
	nop #4		; Originally LDA $6C : BNE exit
endmacro

%doorway_ok($079EF3)	; 0x039EF3 Fire Rod / Ice Rod
%doorway_ok($079F86)	; 0x039F86 Hammer
%doorway_ok($07A00A)	; 0x03A00A Bow
%doorway_ok($07A0BF)	; 0x03A0BF Boomerang
%doorway_ok($07A138)	; 0x03A138 Bombs
%doorway_ok($07A24D)	; 0x03A24D Lamp
%doorway_ok($07A297)	; 0x03A297 Magic Powder
%doorway_ok($07A330)	; 0x03A330 Shovel
%doorway_ok($07A475)	; 0x03A475 Book of Mudora
%doorway_ok($07A49F)	; 0x03A49F Ether
%doorway_ok($07A574)	; 0x03A574 Bombos
%doorway_ok($07A656)	; 0x03A656 Quake
%doorway_ok($07A942)	; 0x03A942 Magic Mirror
%doorway_ok($07AB2B)	; 0x03AB2B Hookshot
%doorway_ok($07ADD6)	; 0x03ADD6 Magic Cape
%doorway_ok($07AEC9)	; 0x03AEC9 Cane of Somaria
%doorway_ok($07AF47)	; 0x03AF47 Cane of Byrna
%doorway_ok($07AFFC)	; 0x03AFFC Bug-Catching Net

;*****************************************************************
; 	Walk through doorways while carrying
;*****************************************************************
; The original game turns doors into walls while Link carries a
; pot, bush or Somaria block. Doors still act as walls while he is
; being knocked back from damage.
;
; Each door transition also cleared Link's carry flags ($0308,
; $0309) while the carried object kept following him. Those writes
; are removed so a door inside one room keeps the object in hand.
; Entering a different room loads that room's objects, which drops
; the carried object and clears the flags the same way as before.

org $07BA38	; 0x03BA38 Vertical doors
	nop #2		; Originally BMI .carrying_something
org $07C502	; 0x03C502 Horizontal doors
	nop #2		; Originally BMI .carrying_something

macro keep_carry(addr)
org <addr>
	nop #6		; Originally STZ $0308 : STZ $0309
endmacro

%keep_carry($07E98C)	; 0x03E98C Transition east
%keep_carry($07E99D)	; 0x03E99D Transition west
%keep_carry($07E9B4)	; 0x03E9B4 Transition north
%keep_carry($07E9C5)	; 0x03E9C5 Transition south
