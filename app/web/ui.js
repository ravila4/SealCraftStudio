/* SealCraft creator UI with bilingual controls, lazy font loading and local catalog access. */
'use strict';
const S=Seal,C=Creator,F=FontRoute,$=id=>document.getElementById(id),esc=C.esc;

const en={
 title:'Craft your seal',undo:'Undo',inscription:'Name or inscription',apply:'Apply',sampleLabel:'Examples',
 moreOptions:'More options',unsaved:'Unsaved changes',
 advanced:'Edit characters',done:'Done',file:'File',save:'Save',about:'About',export:'Export SVG',
 style:'Style',face:'Face',layout:'Layout',finish:'Finish',
 previewPartial:'Select to load remaining forms',nextLook:'Choose a look',nextLayout:'Arrange characters',nextFinish:'Choose ink & border',editText:'Edit inscription',sourceForms:'Source forms',sourcePack:'Load source-form pack (.json)',sourceFormsHint:'Import additional local forms.',sourceLabel:'Source label',sourceLoaded:'Source forms loaded. Choose one for this character.',sourceInvalid:'Could not read this source-form pack.',sourceNoMatch:'No loaded source forms for this character.',chooseStyle:'Starting looks',resetLook:'Reset look',groupSealie:'Small Seal / Sealie',groupWenkai:'Modern Kai / WenKai',
 useLocalFont:'Use your own font (.ttf or .otf)',
 'sealie-classic':'Classic Vermilion','sealie-intaglio':'Carved Intaglio','sealie-bold':'Bold Seal','sealie-slender':'Slender Fine',
 'wenkai-classic':'Modern Kai','wenkai-intaglio':'Modern Intaglio',
 customLook:'Custom look',localLook:'Local font',
 chooseFace:'Choose a face',portrait:'Portrait',landscape:'Landscape',proportions:'Customize outline',resetFace:'Reset outline',
 square:'Square',rectangle:'Rectangle',circle:'Circle',oval:'Oval',gourd:'Gourd',fish:'Fish',
 faceWidth:'Width',faceHeight:'Height',faceLength:'Long side',faceRatio:'Short / long',faceCorner:'Corner radius',
 faceUpper:'Upper lobe',faceLower:'Lower lobe',faceNeck:'Waist width',faceWaist:'Waist position',
 faceBody:'Body fullness',faceTailBase:'Tail base',faceFan:'Tail spread',
 chooseLayout:'Arrange characters',contourNote:'Shape-following layouts reshape the character outlines for this seal. These are modern design adaptations.',reading:'Reading order',autoOrder:'Automatic',
 colRTL:'Columns, right to left',rowRTL:'Rows, right to left',rowLTR:'Rows, left to right',
 balance:'Fine-tune layout',resetLayout:'Reset layout',fit:'Shape fit',splitX:'Left / right',splitY:'Top / bottom',spacing:'Spacing',
 embrace:'Follow the outline',flow:'Sweeping bands',single:'Single',side:'Side by side',stack:'Stacked',asym:'Unequal columns',asymTop:'Unequal rows',
 columns:'Columns',quarter:'Quarters',grid:'Balanced',wide:'Wide bands',tall:'Tall bands',paired:'Contour pairs',
 offsetLobes:'Offset lobes',twoLobes:'Two lobes',topOneBottomTwo:'1 above / 2 below',topTwoBottomOne:'2 above / 1 below',
 lowerOffset:'Lower stack',twoEach:'Two per lobe',oneThreeFan:'1 / 3',oneThreeBand:'1 / 3 rows',
 lobeGrid:'Lobe grid',lobeFan:'Lobe fan',lobeRows:'Lobe rows',
 bodyPair:'Body pair',bodyStack:'Body stack',bodyAsym:'Unequal body',bodyFan:'Body fan',bodyThree:'Three across',
 bodyFour:'Body quarters',bodyBand:'Body band',bodyDiamond:'Body stagger',bodyGrid:'Body grid',bodyRows:'Body rows',
 rectAlong:'Along long side',rectAcross:'Across long side',
 orderCol:'Read each column from top to bottom, starting with the rightmost column and moving left.',
 orderRowR:'Read each row from right to left, starting with the top row and moving down.',
 orderRowL:'Read each row from left to right, starting with the top row and moving down.',
 gourdOrder:'Finish the upper lobe before reading the lower lobe.',upperLobe:'Upper lobe',lowerLobe:'Lower lobe',orderSingle:'One character.',
 orderStaggered:'Read the rightmost slot of each row from top to bottom, then the second slot from the right, and so on.',
 orderNumbered:'This arrangement has offset positions. Use the numbered preview to follow their exact sequence.',
 orderGroups:'Reading groups',orderSequence:'Reading sequence',showOrder:'Show numbered reading order',orderPreview:'Numbered seal reading order',
 chooseFinish:'Ink & border',relief:'Red (relief)',intaglio:'White (intaglio)',mixed:'Mixed',
 border:'Border',singleBorder:'Single',doubleBorder:'Double',brokenBorder:'Broken',noneBorder:'None',
 borderWidth:'Border width',irregular:'Rim texture',wear:'Ink wear',weight:'Stroke weight',
 variation:'New texture',resetFinish:'Reset finish',
 borderLimited:'Double border isn’t available on this curved outline; keeping single border.',
 placement:'Placement & ink',editHint:'Drag on the seal, or use arrow keys and sliders. Only this occurrence moves.',
 size:'Size',rotate:'Rotate',moveX:'Horizontal',moveY:'Vertical',lobeFill:'Lobe stretch',
 resetPlacement:'Reset placement',altForms:'Visual forms',switchCharFont:'Font for this character',
 useLookForm:'Use look default',details:'Details',
 position:'Position',formN:'Form',
 fillMissingKai:'Fill missing with Modern Kai',switchAllKai:'Switch all to Modern Kai',reselectFont:'Reselect font file',
 loadingSealie:'Loading character forms…',loadingWenkai:'Loading Modern Kai font…',
 latinSwitched:'Switched to Modern Kai for Latin text.',
 notInSealie:'Sealie doesn’t include',notInWenkai:'Modern Kai doesn’t include',notInLocal:'This font doesn’t include',
 notInBundled:'Neither Sealie nor Modern Kai includes',
 missingTail:'.',missingBothTail:'. Edit the inscription or choose a local font.',
 unsupportedChars:'includes a special mark that isn’t supported. Try typing the plain character instead.',
 stripVariation:'Use base character without mark',
 editCancelled:'Edit cancelled.',
 invalidText:'Enter 1 to 12 characters.',invalidShape:'That outline proportion isn’t valid.',
 clipNotice:'may extend past the face and be clipped.',partialCut:'may extend outside its white-cut area.',
 overlapNotice:'may overlap a neighbor.',unfit:'Couldn’t fit safely inside the current border.',
 localFontTitle:'Local font',chooseFont:'Choose a static TrueType or OpenType font',
 fontOne:'Apply to this character',fontAll:'Apply to all characters',
 sealCandidates:'Small Seal forms in this font',fontApplied:'Font applied. Undo reverts.',
 fontReady:'Ready',fontVariable:'Variable fonts aren’t supported — please choose a static font file.',
 fontUnreadable:'Couldn’t read that font file.',noFont:'Choose a font file to check coverage.',
 aboutHeading:'About',
 aboutBusiness:'SYUSIK is a small, woman-owned business based in Delaware, USA. We work with partners in China and local craftsmen.',
 aboutStudio:'SealCraft Studio is an open-source application for designing seals in Chinese seal script. You can arrange the characters, adjust the border and export your design as an SVG.',
 licensesHeading:'Licenses',
 aboutCode:'SealCraft Studio code — MIT License',
 aboutTitle:'About & licenses',aboutLxgwSeal:'LXGW Seal alpha — SIL OFL 1.1',aboutWenkai:'LXGW WenKai v1.530 — SIL OFL 1.1',aboutCns:'CNS Shuowen EBAS',aboutUnicodeLicense:'Unicode License V3',
 matchTitle:'Keep your character edits',matchHint:'Confirm how existing edited characters carry over into the new inscription.',
 manual:'Adjust individual matches',resetSuggestion:'Reset suggestion',cancel:'Cancel',applyMatches:'Apply',
 newPosition:'New',keep:'Keep',removed:'Will remove:',matchAuto:'Suggested',edited:'Edited',
 saveArt:'Download layered SVG',exportReady:'Layered SVG download started.',
 exportMissing:'Fill all character positions before downloading SVG.',
 exportPending:'Reselect the saved local font file before downloading SVG.',exportEmpty:'Add at least one character form first.',
 exportUnfit:'Adjust border or size so every character fits before downloading SVG.',
 layerInfo:'Each character and the border are separate editable paths.',
 designExplain:'Bundled fonts restore automatically. For custom fonts, select the original font file again.',
 designTitle:'Open design file',designOpen:'Open design file…',designSave:'Download design file',designApply:'Open design',
 saveAsNew:'Save as new…',editSeal:'Edit seal details…',downloadAndNew:'Download and start new',
 designSaved:'Design file download started.',designLoaded:'Design opened. Undo returns to your previous seal.',
 designInvalid:'Couldn’t open that design file. Your current seal wasn’t changed.',
 designNodeEdits:'This design contains node edits that Studio cannot preserve. Your current design is unchanged.',
 designUnbundled:'This saved design uses historical source traces that aren’t available in this studio.',
 designTraceChanged:'The saved historical trace checksum does not match the available original.',
 designTraceEdits:'This saved historical trace has node edits that this version cannot recover losslessly.',
 designTraceLayout:'This historical design uses a legacy layout that this version cannot reconstruct losslessly.',
 adaptiveFit:'Adaptive fit',
 designDraft:'Apply your typed inscription before saving.',
 designRestored:'Saved font restored.',designMismatch:'That file didn’t match the saved font; nothing changed.',
 designPendingSingle:'Saved design uses a custom font:',designPendingAction:'Reselect the same file to restore it.',
 close:'Close',previewPlace:'Tap a character on the seal to edit it'
};

const zh={
 title:'打造您的印章',undo:'復原',inscription:'姓名或印文',apply:'套用',sampleLabel:'範例',
 moreOptions:'更多選項',unsaved:'尚未儲存變更',
 advanced:'編輯字位',done:'完成',file:'檔案',save:'儲存',about:'關於',export:'匯出 SVG',
 style:'風格',face:'印形',layout:'章法',finish:'印樣',
 previewPartial:'選用後載入其餘字形',nextLook:'選擇風格',nextLayout:'安排字位',nextFinish:'選擇印色與邊框',editText:'編輯印文',sourceForms:'來源字形',sourcePack:'載入來源字形包 (.json)',sourceFormsHint:'匯入其他本機字形。',sourceLabel:'來源標註',sourceLoaded:'已載入來源字形，請選擇此字的字形。',sourceInvalid:'無法讀取此來源字形包。',sourceNoMatch:'目前沒有此字的來源字形。',chooseStyle:'起始風格',resetLook:'重設風格',groupSealie:'小篆 / Sealie',groupWenkai:'現代楷書 / 霞鶩文楷',
 useLocalFont:'使用本機字型 (.ttf 或 .otf)',
 'sealie-classic':'經典朱文','sealie-intaglio':'古樸白文','sealie-bold':'厚重篆刻','sealie-slender':'清雅細朱',
 'wenkai-classic':'現代楷印','wenkai-intaglio':'現代白文',
 customLook:'自訂風格',localLook:'本機字型',
 chooseFace:'選擇印面',portrait:'直式',landscape:'橫式',proportions:'自訂輪廓',resetFace:'重設輪廓',
 square:'方形',rectangle:'長方形',circle:'圓形',oval:'橢圓形',gourd:'葫蘆形',fish:'魚形',
 faceWidth:'寬度',faceHeight:'高度',faceLength:'長邊',faceRatio:'短邊比例',faceCorner:'圓角',
 faceUpper:'上瓣寬',faceLower:'下瓣寬',faceNeck:'腰寬',faceWaist:'腰部位置',
 faceBody:'魚身厚度',faceTailBase:'尾端根部',faceFan:'尾端展幅',
 chooseLayout:'安排字位',contourNote:'貼合印面的章法會調整字形輪廓，為現代設計變化。',reading:'閱讀次序',autoOrder:'自動',
 colRTL:'直列，從右至左',rowRTL:'橫列，從右至左',rowLTR:'橫列，從左至右',
 balance:'微調章法',resetLayout:'重設章法',fit:'字形貼合',splitX:'左右平衡',splitY:'上下平衡',spacing:'間距',
 embrace:'貼合印面',flow:'流線分區',single:'單字',side:'並排',stack:'上下',asym:'左右不等',asymTop:'上下不等',
 columns:'直列',quarter:'四分',grid:'均衡分區',wide:'寬欄',tall:'直欄',paired:'圓面雙字列',
 offsetLobes:'斜分雙瓣',twoLobes:'雙瓣上下',topOneBottomTwo:'上一下二',topTwoBottomOne:'上二下一',
 lowerOffset:'下瓣直分',twoEach:'各瓣兩字',oneThreeFan:'一加三',oneThreeBand:'一加三橫列',
 lobeGrid:'雙瓣均衡',lobeFan:'雙瓣展開',lobeRows:'雙瓣直列',
 bodyPair:'魚身並列',bodyStack:'魚身上下',bodyAsym:'魚身不等分',bodyFan:'魚身展開',bodyThree:'魚身三字',
 bodyFour:'魚身四分',bodyBand:'魚身橫列',bodyDiamond:'魚身交錯',bodyGrid:'魚身分區',bodyRows:'魚身橫列',
 rectAlong:'沿長邊',rectAcross:'沿短邊',
 orderCol:'由最右直列開始，每一直列由上而下閱讀，再向左移至下一直列。',
 orderRowR:'由最上橫列開始，每一橫列由右至左閱讀，再向下移至下一橫列。',
 orderRowL:'由最上橫列開始，每一橫列由左至右閱讀，再向下移至下一橫列。',
 gourdOrder:'先讀完上瓣，再讀下瓣。',upperLobe:'上瓣',lowerLobe:'下瓣',orderSingle:'單字。',
 orderStaggered:'先由上而下閱讀各橫列最右字位，再讀各橫列右起第二字位，依此類推。',
 orderNumbered:'此章法的字位交錯，請使用編號預覽確認實際閱讀順序。',
 orderGroups:'閱讀分組',orderSequence:'閱讀順序',showOrder:'顯示閱讀順序編號',orderPreview:'印樣閱讀順序編號',
 chooseFinish:'印色與邊框',relief:'朱文',intaglio:'白文',mixed:'朱白相間',
 border:'邊框',singleBorder:'單框',doubleBorder:'雙框',brokenBorder:'斷續框',noneBorder:'無框',
 borderWidth:'邊框粗細',irregular:'邊框質感',wear:'印面磨損',weight:'筆畫粗細',
 variation:'換一組紋理',resetFinish:'重設印樣',
 borderLimited:'此彎曲輪廓不支援雙框，保留單框。',
 placement:'位置與印色',editHint:'在印面上拖曳，或使用方向鍵與滑桿。只移動目前字位。',
 size:'大小',rotate:'旋轉',moveX:'水平移動',moveY:'垂直移動',lobeFill:'瓣面延展',
 resetPlacement:'重設位置',altForms:'可選字形',switchCharFont:'替換此字字型',
 useLookForm:'恢復風格預設',details:'字形資訊',
 position:'字位',formN:'字形',
 fillMissingKai:'缺字改用現代楷書',switchAllKai:'全部改用現代楷書',reselectFont:'重新選取字型檔',
 loadingSealie:'載入字形…',loadingWenkai:'載入現代楷書字型…',
 latinSwitched:'拉丁字母已自動切換為現代楷書。',
 notInSealie:'Sealie 未收錄',notInWenkai:'霞鶩文楷未收錄',notInLocal:'此字型未收錄',
 notInBundled:'Sealie 與霞鶩文楷皆未收錄',
 missingTail:'。',missingBothTail:'。請修改印文，或選用本機字型。',
 unsupportedChars:'含有不支援的特殊符號，請改輸入一般字元。',
 stripVariation:'改用不含變體符號的原字',
 editCancelled:'已取消變更。',
 invalidText:'請輸入 1 至 12 個字。',invalidShape:'此輪廓比例無法套用。',
 clipNotice:'可能超出印面邊界並被裁切。',partialCut:'可能超出白文底塊範圍。',
 overlapNotice:'可能與鄰字重疊。',unfit:'目前邊框下無法安全放入此字。',
 localFontTitle:'本機字型',chooseFont:'選擇靜態 TrueType 或 OpenType 字型',
 fontOne:'套用至此字位',fontAll:'套用至全部字位',
 sealCandidates:'此字型內的小篆字形',fontApplied:'已套用字型；可復原。',
 fontReady:'已就緒',fontVariable:'不支援可變字型，請選取靜態字型檔。',
 fontUnreadable:'無法讀取此字型檔。',noFont:'請選取字型檔以檢查支援情形。',
 aboutHeading:'關於',
 aboutBusiness:'SYUSIK 是一家由女性擁有的小型企業，位於美國德拉瓦州。我們與中國的合作夥伴及本地工匠合作。',
 aboutStudio:'SealCraft Studio 是一款用於設計篆書印章的開放原始碼應用程式。您可以排列印文、調整邊框，並將設計匯出為 SVG 檔案。',
 licensesHeading:'授權',
 aboutCode:'SealCraft Studio 原始碼 — MIT 授權條款',
 aboutTitle:'關於與授權',aboutLxgwSeal:'霞鶩篆書 alpha — SIL OFL 1.1',aboutWenkai:'霞鶩文楷 v1.530 — SIL OFL 1.1',aboutCns:'全字庫說文解字 EBAS',aboutUnicodeLicense:'Unicode 授權 V3',
 matchTitle:'保留既有修改',matchHint:'確認已修改字位在新印文中的對應方式。',
 manual:'調整個別對應',resetSuggestion:'重設建議',cancel:'取消',applyMatches:'套用',
 newPosition:'新增',keep:'保留',removed:'將移除：',matchAuto:'建議',edited:'已修改',
 saveArt:'下載分層 SVG',exportReady:'已開始下載分層 SVG。',
 exportMissing:'請先完成所有字位，再匯出 SVG。',
 exportPending:'請先重新選取原字型檔，再匯出 SVG。',exportEmpty:'請先選擇至少一個字形。',
 exportUnfit:'請調整邊框或大小讓所有字位放入印面。',
 layerInfo:'邊框與每個字位均為獨立可編輯向量路徑。',
 designExplain:'內含字型會自動還原。自訂字型須重新選取原始字型檔。',
 designTitle:'開啟設計檔',designOpen:'開啟設計檔…',designSave:'下載設計檔',designApply:'開啟設計',
 saveAsNew:'另存新印章…',editSeal:'編輯印章資料…',downloadAndNew:'下載並新建',
 designSaved:'已開始下載設計檔。',designLoaded:'已開啟設計；可復原至先前的印章。',
 designInvalid:'無法開啟此設計檔；目前印章未變更。',
 designNodeEdits:'此設計含有工作室無法保留的節點編輯。目前的設計未變更。',
 designUnbundled:'此設計檔使用歷史原圖描線，本版本未內含相符的來源檔案。',
 designTraceChanged:'歷史描線的儲存校驗碼與現有原始描線不符。',
 designTraceEdits:'此歷史描線含有本版本無法無損還原的節點編輯。',
 designTraceLayout:'此歷史設計使用本版本無法無損還原的舊版章法。',
 adaptiveFit:'自適應配置',
 designDraft:'儲存前請先套用輸入的印文。',
 designRestored:'已還原原字型。',designMismatch:'檔案與原儲存字型不符；未做變更。',
 designPendingSingle:'此設計使用本機字型：',designPendingAction:'請重新選取相同檔案以還原。',
 close:'關閉',previewPlace:'點選印面上的字即可編輯'
};

Object.assign(en,{chooseAnotherFont:'Choose another font',chooseStyle:'Weight presets',chooseFinish:'Texture & wear',placement:'Placement',useLookForm:'Reset this form',sealDimensions:'Seal dimensions',widthMm:'Width (mm)',heightMm:'Height (mm)',applyDimensions:'Apply dimensions',clearDimensions:'Clear dimensions',dimensionsHint:'Sets the seal proportions and SVG page size.',fontFamily:'Font for the inscription',fontReplacement:'Choosing a font replaces all forms, including historical choices. Undo restores them.',fontVariants:'Variants for this character',individualInk:'Individual character ink',fontAll:'Apply font to inscription',polarityTitle:'Ink polarity'});
Object.assign(zh,{chooseAnotherFont:'選擇其他字型',chooseStyle:'預設筆畫粗細',chooseFinish:'質感與磨損',placement:'位置調整',useLookForm:'重設此字形',sealDimensions:'印章尺寸',widthMm:'寬度（毫米）',heightMm:'高度（毫米）',applyDimensions:'套用尺寸',clearDimensions:'清除尺寸',dimensionsHint:'設定印面比例及 SVG 頁面尺寸。',fontFamily:'整體印文字型',fontReplacement:'選擇字型會替換所有字形（包括歷史字形）。可復原。',fontVariants:'此字的異體字形',individualInk:'個別文字朱白',fontAll:'套用字型至印文',polarityTitle:'朱白文'});
Object.assign(en,{characters:'Characters',placement:'Placement & weight',newSeal:'New seal',characterWeight:'Character weight',characterWeightHint:'Negative adjustments thin the strokes. Strong thinning may remove fine details.',newUnsaved:'You have unsaved changes. You can recover this seal with Undo during this session.',saveAndNew:'Save and start new',discardAndNew:'Discard and start new'});
Object.assign(zh,{characters:'文字',placement:'位置與粗細',newSeal:'新建印章',characterWeight:'個別筆畫粗細',characterWeightHint:'負值可讓筆畫變細。過度變細可能使細節消失。',newUnsaved:'尚有未儲存的修改。本次工作期間可使用復原取回目前的印章。',saveAndNew:'儲存並新建',discardAndNew:'放棄並新建'});
Object.assign(en,{moveCharacters:'Move characters',doneMoving:'Done moving',previewPlace:'Click a character to move it'});
Object.assign(zh,{moveCharacters:'移動文字',doneMoving:'完成移動',previewPlace:'點選印面文字以移動'});
Object.assign(en,{proportionalSize:'Proportional size',unlockStretch:'Unlock width & height',lockStretch:'Lock width & height',characterWidth:'Character width',characterHeight:'Character height',resetSize:'Reset size',stretchHint:'Size adjusts both axes. Unlocked width and height are relative to that size.'});
Object.assign(zh,{proportionalSize:'等比例大小',unlockStretch:'解鎖寬度與高度',lockStretch:'鎖定寬度與高度',characterWidth:'文字寬度',characterHeight:'文字高度',resetSize:'重設大小',stretchHint:'大小會等比例縮放；解鎖後可相對調整寬度及高度。'});
Object.assign(en,{wear:'Ink speckling',wearEffects:'Impression damage',wearIntensity:'Intensity',edgeWear:'Edge wear',wearChips:'Chips',wearCracks:'Fine cracks',variation:'New variation',wearHint:'Simulates missing ink with an editable SVG mask. Intensity at zero keeps these effects off.',wearExport:'Wear is a live SVG mask. A cutter requires path subtraction.'});
Object.assign(zh,{wear:'印墨斑點',wearEffects:'印痕磨損',wearIntensity:'強度',edgeWear:'邊緣磨損',wearChips:'缺角',wearCracks:'細裂紋',variation:'新變化',wearHint:'以可編輯 SVG 遮罩模擬缺墨。強度為零時關閉此效果。',wearExport:'磨損使用 SVG 遮罩。若要切割，需進一步做路徑相減。'});
Object.assign(en,{
 custom:'Custom outline',uploadCustom:'Upload custom…',customHint:'Choose a local SVG or a clear photo, scan or drawing of a single closed outline. Only the outside edge becomes the seal face. Files stay on this device.',
 customFileLabel:'Outline file',customOriginal:'Original',customResult:'Face outline',customThreshold:'Detection threshold',customThresholdHelp:'Higher values exclude faint or translucent pixels.',customApply:'Use outline',
 customLoading:'Reading local outline…',customReady:'Outline ready. Fine detail is simplified into editable border points.',
 customNoOutline:'Could not find a clear closed outline. Adjust the detection threshold, or leave a contrasting margin around the outline.',
 customMultiple:'Several separate shapes were detected. Crop to one outline or adjust the detection threshold.',
 customComplex:'The outline is too intricate or narrow to use as a seal. Try a simpler closed contour.',
 customInvalid:'Could not read this image. Choose an SVG, PNG, JPEG or WebP under 12 MB.',
 customSvgUnsupported:'This SVG uses unsupported or unsafe features. Export a simple path or shape SVG, or provide a raster image.',
 customDimensions:'This outline does not fit the current proportions. Clear or adjust the seal dimensions, then try again.'
});
Object.assign(zh,{
 custom:'自訂輪廓',uploadCustom:'上傳自訂輪廓…',customHint:'選擇本機 SVG 或單一閉合輪廓的清晰照片、掃描圖或繪圖。僅將外緣用作印面。檔案留在此裝置。',
 customFileLabel:'輪廓檔案',customOriginal:'原圖',customResult:'印面輪廓',customThreshold:'偵測閾值',customThresholdHelp:'數值愈高，愈會排除顏色較淡或半透明的像素。',customApply:'使用輪廓',
 customLoading:'正在讀取本機輪廓…',customReady:'輪廓已就緒。細節已簡化為可編輯的邊框節點。',
 customNoOutline:'找不到清晰的閉合輪廓。請調整偵測閾值，或在輪廓周圍保留高對比度的留白。',
 customMultiple:'偵測到多個分離圖形。請裁切至單一輪廓或調整偵測閾值。',
 customComplex:'輪廓過於複雜或狹窄，無法用作印面。請嘗試較簡單的閉合輪廓。',
 customInvalid:'無法讀取圖像。請選擇小於 12 MB 的 SVG、PNG、JPEG 或 WebP。',
 customSvgUnsupported:'此 SVG 含有不支援或不安全的功能。請匯出簡單路徑或形狀 SVG，或使用點陣圖。',
 customDimensions:'輪廓不適合目前比例。請清除或調整印面尺寸後再試。'
});
Object.assign(en,{
 physicalOrder:'Order a physical seal',physicalOrderComingSoon:'Coming soon from SYUSIK',
 physicalOrderIntro:'Ordering is not available yet. Explore three proposed ways to turn your design into a physical seal with SYUSIK.',
 physicalArtist:'Talk directly with a SYUSIK artist',physicalArtistHint:'Discuss your design, stone and carving preferences.',
 physicalStock:'Match to a SYUSIK in-stock stone',physicalStockHint:'Explore stones suited to the style and shape of your seal.',
 physicalCustom:'Custom-made stone',physicalCustomHint:'Explore a stone made to your design’s proportions and preferences.',
 physicalOrderPrivacy:'No orders, messages or design files are sent.',
 physicalArtistUnavailable:'SYUSIK artist consultations are not available yet.',
 physicalStockUnavailable:'Matching to an in-stock stone is not available yet.',
 physicalCustomUnavailable:'Custom-made stone requests are not available yet.'
});
Object.assign(zh,{
 physicalOrder:'訂製實體印章',physicalOrderComingSoon:'SYUSIK 即將推出',
 physicalOrderIntro:'訂製服務尚未開放。目前可先了解與 SYUSIK 合作製作實體印章的三種構想。',
 physicalArtist:'直接與 SYUSIK 藝術家洽談',physicalArtistHint:'討論印章設計、印材及篆刻偏好。',
 physicalStock:'配對 SYUSIK 現貨印石',physicalStockHint:'探索適合印章風格及形狀的現貨印石。',
 physicalCustom:'訂製印石',physicalCustomHint:'探索依照設計比例及偏好製作的印石。',
 physicalOrderPrivacy:'不會傳送訂單、訊息或設計檔。',
 physicalArtistUnavailable:'SYUSIK 藝術家諮詢尚未開放。',
 physicalStockUnavailable:'現貨印石配對服務尚未開放。',
 physicalCustomUnavailable:'訂製印石服務尚未開放。'
});
Object.assign(en,{
 redo:'Redo',exportShort:'Export',zoom:'Zoom',fullPreview:'Full preview',resizePanel:'Enlarge controls',
 moveShort:'Move',inkStyle:'Ink style',reset:'Reset',reliefShort:'Relief',intaglioShort:'Intaglio'
});
Object.assign(zh,{
 redo:'重做',exportShort:'匯出',zoom:'縮放',fullPreview:'全螢幕預覽',resizePanel:'放大控制區',
 moveShort:'移動',inkStyle:'朱白文',reset:'重設',reliefShort:'朱文',intaglioShort:'白文'
});
Object.assign(en,{
 importSeal:'Import seal',sealImage:'PNG or SVG',pickSeal:'Choose one seal from the image.',anotherSeal:'Choose a different seal',
 sealVector:'Editable seal',assignForms:'Assign one character to each form',adjustRegions:'Adjust character regions',
 oneForm:'One character',twoColumns:'Two columns',twoRows:'Two rows',fourForms:'Two rows and two columns',
 dividerX:'Vertical divider',dividerY:'Horizontal divider',customForms:'Custom forms',customForm:'Custom form',
 sealReuse:'You can reuse these forms in Characters during this session. Saving the design includes the forms it uses.',
 formsOnly:'Add forms only',formsAdded:'Custom forms added. Select a matching character to use them.',
 sealInvalid:'Choose a clear PNG or a simple SVG under 12 MB.',sealEmpty:'No usable forms found. Try a closer crop.',
 sealRegionError:'A region has no usable form. Adjust the layout or split.',sealLabelError:'Enter a single character for each form.',
 sealEdited:'Opening this seal replaces the current design. Undo brings it back.'
});
Object.assign(zh,{
 importSeal:'匯入印章',sealImage:'PNG 或 SVG',pickSeal:'請選擇一方印章。',anotherSeal:'選擇其他印章',
 sealVector:'可編輯印章',assignForms:'為每個字形指定一個字',adjustRegions:'調整字形區域',
 oneForm:'單字',twoColumns:'左右兩字',twoRows:'上下兩字',fourForms:'兩行兩列',
 dividerX:'垂直界線',dividerY:'水平界線',customForms:'自訂字形',customForm:'自訂字形',
 sealReuse:'本次使用期間可在「文字」重複選用這些字形。儲存設計時會包含使用到的字形。',
 formsOnly:'只加入字形',formsAdded:'已加入自訂字形。選取相應的文字即可使用。',
 sealInvalid:'請選擇小於 12 MB 的清晰 PNG 或簡單 SVG。',sealEmpty:'找不到可用字形，請試著裁切圖片。',
 sealRegionError:'部分區域沒有可用字形，請調整佈局或分界位置。',sealLabelError:'每個字形請輸入一個字。',
 sealEdited:'匯入將取代目前的設計，可用復原取回。'
});
let lang='en';
const tr=k=>(lang==='zh'?zh[k]:en[k])||en[k]||k;

// Session outline registry hydrated instantly from starter-outlines.js (0 MB eager font load!)
const G=[];
const bundledSources=[];
let invalidPilot=false;
if(globalThis.SealCraftSourceFormsPilot!==undefined){
 try{
  SourceForms.importPack(JSON.stringify(globalThis.SealCraftSourceFormsPilot),bundledSources);
 }catch(error){
  if(error.message!=='INVALID_SOURCE_FORM')throw error;
  invalidPilot=true;
 }
}
G.push(...bundledSources);
const starterMaps=F.hydrateStarter(globalThis.SealCraftStarterOutlines,G);
const sealieResolved=new Map(starterMaps.sealie);
let fullWenkai=null,loadingWenkai=null;
const bundledTtfManifests={
 lxgwseal:globalThis.SealCraftLxgwSealManifest,
 cns:globalThis.SealCraftCnsManifest,
 jingfeng:globalThis.SealCraftJingfengManifest,
 chongxi:globalThis.SealCraftChongxiManifest
};
const bundledTtfFonts=new Map(),loadingBundledTtf=new Map();
const kaiyuanManifest=globalThis.SealCraftKaiyuanManifest;
const bundledCffFiles={
 sealsans:{name:'SealSans-Regular_v1.otf',size:5793816,sha256:F.BUNDLED_HASHES.sealsans,bundledDefault:true},
 kaiyuan:{name:kaiyuanManifest.filename,size:kaiyuanManifest.byteLength,sha256:kaiyuanManifest.sha256,bundledDefault:true}
};
const bundledCffFonts=new Map(),loadingBundledCff=new Map();
let userFont=null,fontLoadSerial=0;
const localFonts=new Map();

let s=C.create(G,'王安','sealie-classic');
const history=[],redoHistory=[];
let tab='style',pending=null,choices={},suggestion=null,gesture=null,drag=null,lastScene=null;
let designBaseline=JSON.stringify(s),designCandidate=null,designSerial=0,statusNote='',renderedInscription=null,loadSerial=0;

const p=()=>S.position(s);
const g=()=>G.find(x=>x.id===p().glyph);
const stateCopy=()=>C.clone(s);

function setLoadStatus(msg=''){
 $('loadStatus').textContent=msg;
 $('loadStatus').hidden=!msg;
}

function getSealieTuple(cp){
 const key=SealCraftOfflineFont.shardKeyForScalar(cp);
 const shard=SealCraftOfflineFont.getCachedSealieShard(key);
 return shard?shard[cp.toString(16).toUpperCase()]||null:null;
}

async function ensureSealieScalars(cps){
 const keys=[...new Set(cps.map(cp=>SealCraftOfflineFont.shardKeyForScalar(cp)))].filter(k=>!SealCraftOfflineFont.getCachedSealieShard(k));
 if(!keys.length)return;
 setLoadStatus(tr('loadingSealie'));
 try{
  await Promise.all(keys.map(k=>SealCraftOfflineFont.loadSealieShard(k)));
 }finally{setLoadStatus('')}
}

async function ensureWenkai(){
 if(fullWenkai)return fullWenkai;
 if(loadingWenkai)return loadingWenkai;
 setLoadStatus(tr('loadingWenkai'));
 loadingWenkai=(async()=>{
  const m=globalThis.SealCraftFontManifest;
  const bytes=await SealCraftOfflineFont.loadBundled('wenkai');
  const loaded=F.load(bytes,{name:m.filename,size:m.byteLength,sha256:m.sha256,bundledDefault:true});
  if(!loaded.ok)throw Error(loaded.code);
  fullWenkai=loaded;
  return loaded;
 })();
 try{return await loadingWenkai}
 finally{loadingWenkai=null;setLoadStatus('')}
}

async function ensureBundledTtf(key){
 if(bundledTtfFonts.has(key))return bundledTtfFonts.get(key);
 if(loadingBundledTtf.has(key))return loadingBundledTtf.get(key);
 const job=(async()=>{
  const m=bundledTtfManifests[key];
  const bytes=await SealCraftOfflineFont.loadBundled(key);
  const loaded=F.load(bytes,{name:m.filename,size:m.byteLength,sha256:m.sha256,bundledDefault:true});
  if(!loaded.ok)throw Error(loaded.code);
  bundledTtfFonts.set(key,loaded);
  return loaded;
 })();
 loadingBundledTtf.set(key,job);
 try{return await job}finally{loadingBundledTtf.delete(key)}
}
function cffScalars(chars,extra=[]){
 const cps=new Set(extra);
 for(const char of chars){
  if(Array.from(char).length===1)cps.add(char.codePointAt(0));
  const spec=F.sealieCandidateScalars(char);
  if(spec.ok)for(const entry of spec.entries)cps.add(entry.sealCp);
 }
 return [...cps];
}
async function requestCff(cps,bytes=null,key=null){
 if(location.protocol==='file:')throw Error('CFF_EXTRACTOR_UNAVAILABLE');
 const params=new URLSearchParams({scalars:cps.join(',')});
 if(key)params.set('font',key);
 const url='/api/cff-outline?'+params;
 const response=await fetch(url,bytes?{method:'POST',headers:{'Content-Type':'application/octet-stream'},body:bytes}:undefined);
 if(!response.ok)throw Error('CFF_EXTRACTOR_UNAVAILABLE');
 return response.json();
}
async function ensureBundledCff(key,chars,extra=[]){
 while(loadingBundledCff.has(key))await loadingBundledCff.get(key);
 let loaded=bundledCffFonts.get(key);
 const needed=cffScalars(chars,extra).filter(cp=>!loaded?.cffRequested.has(cp));
 if(!needed.length)return loaded;
 const job=(async()=>{
  for(let i=0;i<needed.length;i+=128){
   const batch=needed.slice(i,i+128),reply=await requestCff(batch,null,key);
   if(!loaded){
    loaded=F.loadCff(reply,bundledCffFiles[key],batch);
    bundledCffFonts.set(key,loaded);
   }else F.mergeCff(loaded,reply,batch);
  }
  return loaded;
 })();
 loadingBundledCff.set(key,job);
 try{return await job}finally{loadingBundledCff.delete(key)}
}
async function prepareCustomCff(loaded,chars,extra=[]){
 if(!loaded?.cffBytes)return;
 const needed=cffScalars(chars,extra).filter(cp=>!loaded.cffRequested.has(cp));
 for(let i=0;i<needed.length;i+=128){
  const batch=needed.slice(i,i+128);F.mergeCff(loaded,await requestCff(batch,loaded.cffBytes),batch);
 }
}
async function loadCustomCff(bytes,file,chars,extra=[]){
 const cps=cffScalars(chars,extra);
 if(!cps.length)throw Error('CFF_INPUT_UNSUPPORTED');
 const batch=cps.slice(0,128),reply=await requestCff(batch,bytes);
 const loaded=F.loadCff(reply,file,batch);
 loaded.cffBytes=bytes;
 await prepareCustomCff(loaded,chars,extra);
 return loaded;
}
function getSealieAlternatives(char){
 if(sealieResolved.has(char))return sealieResolved.get(char);
 const res=F.resolveSealieFromShards(getSealieTuple,char,G,globalThis.SealCraftSealieManifest);
 if(res.ok){sealieResolved.set(char,res.alternatives);return res.alternatives;}
 return [];
}

async function prepareCharsForStyle(style,chars){
 if(style==='sealie'){
  const needed=[];
  for(const ch of new Set(chars)){
   if(sealieResolved.has(ch))continue;
   const spec=F.sealieCandidateScalars(ch);
   if(spec.ok)for(const e of spec.entries)needed.push(e.sealCp);
  }
  if(needed.length)await ensureSealieScalars(needed);
  for(const ch of new Set(chars)){
   if(sealieResolved.has(ch))continue;
   const res=F.resolveSealieFromShards(getSealieTuple,ch,G,globalThis.SealCraftSealieManifest);
   if(res.ok)sealieResolved.set(ch,res.alternatives);
  }
  return;
 }
 if(style==='wenkai'){
  const missing=[...new Set(chars)].filter(ch=>!C.styleGlyph(G,ch,'wenkai'));
  if(!missing.length)return;
  const loaded=await ensureWenkai();
  for(const ch of missing)F.buildExact(loaded,ch,G);
 }
}

const builtinFamilies=['sealie','wenkai','lxgwseal','cns','sealsans','kaiyuan','jingfeng','chongxi'];
function fontRef(target=s){return target.fontChoice||(builtinFamilies.includes(target.style)?{key:target.style}:null)}
function familyName(ref){
 return ({sealie:'Sealie',wenkai:'LXGW WenKai',lxgwseal:'LXGW Seal',cns:lang==='zh'?'全字庫說文解字':'CNS Shuowen',sealsans:'Seal Sans',kaiyuan:lang==='zh'?'開元小篆':'Kaiyuan Small Seal',jingfeng:lang==='zh'?'敬峰中山王篆':'Jingfeng Zhongshan',chongxi:lang==='zh'?'崇羲篆體':'Chongxi Small Seal'})[ref?.key]||ref?.file?.name||tr('localLook');
}
function familyId(ref){return ref.key==='local'?'local:'+ref.file.sha256:ref.key}
function availableFamilies(){return [...builtinFamilies.map(key=>({key})),...Array.from(localFonts.values(),f=>({key:'local',file:{name:f.file.name,size:f.file.size,sha256:f.file.sha256}}))]}
function positionReadings(q,target=s){
 const tokens=target.positions.map(pos=>pos.char);
 const preferred=Traditional.preferred(tokens)[target.positions.indexOf(q)];
 return Traditional.readings(q.char,preferred);
}
function familyOptions(ref,q,target=s){
 return positionReadings(q,target).flatMap(char=>formsForCharacter(ref,char));
}
function formsForCharacter(ref,char){
 if(!ref)return [];
 if(ref.key==='sealie')return getSealieAlternatives(char).map(a=>a.glyph);
 const loaded=(ref.key==='wenkai'?fullWenkai:null)||bundledTtfFonts.get(ref.key)||bundledCffFonts.get(ref.key)||localFonts.get(ref.file?.sha256);
 if(ref.key==='wenkai'){const starter=C.styleGlyph(G,char,'wenkai');if(starter)return [starter]}
 return loaded?.ok?F.fontChoices(loaded,char,G):[];
}
async function prepareFont(ref,chars){
 chars=[...new Set(chars.flatMap(char=>Traditional.readings(char)))];
 if(!ref)return;
 if(ref.key==='sealie'||ref.key==='wenkai')return prepareCharsForStyle(ref.key,chars);
 if(Object.hasOwn(bundledTtfManifests,ref.key))return ensureBundledTtf(ref.key);
 if(Object.hasOwn(bundledCffFiles,ref.key))return ensureBundledCff(ref.key,chars);
 if(ref.key==='local')return prepareCustomCff(localFonts.get(ref.file.sha256),chars);
}
function resolvePositionGlyph(q,target=s){
 const options=familyOptions(fontRef(target),q,target);
 return options.find(g=>q.sealieCp!=null&&g.localOutline.codePoint===q.sealieCp)||options[0]||null;
}
function syncUnpinnedPositions(target=s,refreshFallback=false){
 const ref=fontRef(target);
 if(!ref||ref.key==='local'&&!localFonts.has(ref.file.sha256))return;
 for(const q of target.positions){
  if(C.pinned(q)||q.sealieCp!=null)continue;
  if(q.glyph&&!(refreshFallback&&q.resolved))continue;
  C.assign(q,resolvePositionGlyph(q,target),true);
 }
}
async function applyFontChoice(ref){
 const serial=++loadSerial,target=s;
 try{
  await prepareFont(ref,s.positions.map(q=>q.char));
  if(serial!==loadSerial||s!==target)return;
  action('font',()=>C.applyFont(s,ref,s.positions.map(q=>familyOptions(ref,q)[0]||null)));
 }catch(err){if(serial===loadSerial)warnText(String(err.message||err))}
}

function clearRedo(){
 redoHistory.length=0;
 $('redo').disabled=true;
}
function markEdited(){
 clearRedo();
 $('saveConfirmation').hidden=true;
 $('saveQuickStatus').hidden=true;
}
function record(label){
 S.remember(s,history,label);
 markEdited();
}
function action(label,fn){record(label);fn();statusNote='';render(label==='inscription')}

function shapeIcon(shape){
 const poly=S.faceGeometry({...s,shape}).poly;
 return '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="'+S.polyPath(poly)+'" fill="#a6302712" stroke="#a63027" stroke-width="2.7" stroke-linejoin="round"/></svg>';
}
function formIcon(glyph){
 if(!glyph?.localOutline)return '<svg viewBox="0 0 100 100" aria-hidden="true"><path d="M22 22H78V78H22Z" fill="none" stroke="#bcb2a6" stroke-dasharray="4 4"/></svg>';
 const o=glyph.localOutline.svg,w=o.localWidth,h=o.localHeight,m=Math.max(w,h)*.12;
 const paint=o.stroke?'fill="none" stroke="#a63027" stroke-width="'+o.stroke+'" stroke-linecap="round" stroke-linejoin="round"':'fill="#a63027"';
 return '<svg viewBox="'+[-w/2-m,-h/2-m,w+2*m,h+2*m].join(' ')+'" aria-hidden="true"><path '+paint+' fill-rule="'+(o.fillRule==='evenodd'?'evenodd':'nonzero')+'" d="'+esc(o.centeredPathD)+'"/></svg>';
}
function choice(attr,label,svg,selected,sub='',disabled=false){
 return '<button type="button" class="choice" '+attr+' aria-pressed="'+selected+'"'+(disabled?' disabled':'')+'><span class="mini">'+svg.replace(/ role="img" aria-label="[^"]*"/,' aria-hidden="true"')+'</span><strong>'+esc(label)+'</strong>'+(sub?'<small>'+esc(sub)+'</small>':'')+'</button>';
}
function getCard(e,key){return e.target.closest('[data-'+key+']')?.getAttribute('data-'+key)}
function restore(id,selector){$(id)?.querySelector(selector)?.focus()}
function warnText(t){$('error').textContent=t||'';$('error').hidden=!t}
function glyphSourceName(x){
 if(!x?.localOutline)return '';
 if(x.customRecord)return tr('customForm');
 if(x.sourceRecord)return lang==='zh'?'歷史字形':'Historical form';
 if(x.provenance?.bundledKey==='sealie')return 'Sealie';
 if(x.provenance?.file?.sha256==='e8501dc9747190936a222576c9b0b6f918ff335afa5696c3fda3acba1a9574e2')return lang==='zh'?'全字庫說文解字':'CNS Shuowen';
 if(x.provenance?.bundledKey==='lxgwseal')return lang==='zh'?'霞鶩篆書':'LXGW Seal';
 if(['kaiyuan','jingfeng','chongxi'].includes(x.provenance?.bundledKey))return familyName({key:x.provenance.bundledKey});
 if(x.provenance?.bundledKey==='wenkai')return lang==='zh'?'霞鶩文楷':'LXGW WenKai';
 return x.provenance?.fullName||x.provenance?.file?.name||tr('localLook');
}

function placementWarnings(a){
 return a.regions.flatMap(r=>{
  const label=r.position.char+' (#'+(r.index+1)+') ';
  return [
   r.placement.mayClip?label+tr('clipNotice'):null,
   r.placement.mayLeaveField?label+tr('partialCut'):null,
   r.placement.mayOverlap?label+tr('overlapNotice'):null
  ].filter(Boolean);
 });
}

function renderArt(){
 const a=C.layered(s,G,'main',{label:lang==='zh'?'即時印樣':'Live seal'});lastScene=a;
 $('art').innerHTML=a.svg;
 if(tab==='layout')renderReadingOrder();

 const n=s.positions.length;

 const filled=a.regions.filter(r=>r.glyph&&r.placement.valid).length;
 $('status').textContent=statusNote?tr(statusNote):(filled<n?`${filled}/${n}`:'');

 // Pending custom font reselect bar (strict exact-file restoration after reload)
 const pendingPos=s.positions.filter(q=>q.pendingFont);
 const ref=fontRef();
 const missingLocal=ref?.key==='local'&&!localFonts.has(ref.file.sha256);
 if(pendingPos.length||missingLocal){
  const names=[...new Set([...pendingPos.map(q=>q.pendingFont.file.name),...(missingLocal?[ref.file.name]:[])])].join(', ');
  $('pendingBar').hidden=false;
  $('pendingMsg').textContent=`${tr('designPendingSingle')} ${names}. ${tr('designPendingAction')}`;
 }else{
  $('pendingBar').hidden=true;
 }

 // Plain-language missing-coverage & unsupported-sequence fallback bar
 // Missing font coverage preserves the inscription and leaves the position available for a form.
 const missingPos=s.positions.filter(q=>!q.glyph&&!q.pendingFont);
 const uncoveredPos=missingPos.filter(q=>F.candidates(null,q.char).ok);
 $('coverageSource').hidden=!uncoveredPos.some(q=>/^\p{Script=Han}$/u.test(q.char));
 $('coverageBar').hidden=!missingPos.length;
 if(missingPos.length){
  const chars=[...new Set(missingPos.map(q=>q.char))].join('、');
  $('coverageMsg').textContent=lang==='zh'?familyName(fontRef())+' 缺少字形：'+chars+'。請選擇其他字型或歷史字形。':familyName(fontRef())+' has no forms for '+chars+'. Choose another font or historical forms.';
 }

 const warnings=[];
 if(a.regions.some(r=>r.glyph&&!r.placement.valid))warnings.push(tr('unfit'));
 warnings.push(...placementWarnings(a));
 warnText(warnings.join(' '));

 const placementOpen=tab==='advanced'&&$('localTransforms').open&&!$('tools').hidden;
 $('guide').hidden=!placementOpen;$('art').disabled=placementOpen;
 $('moveCharacters').hidden=false;$('moveCharacters').setAttribute('aria-pressed',String(placementOpen));
 $('moveCharacters').querySelector('span').textContent=tr(placementOpen?'done':'moveShort');
 $('moveCharacters').setAttribute('aria-label',tr(placementOpen?'doneMoving':'moveCharacters'));
 if(placementOpen){
  const active=a.regions.find(r=>r.id===s.active),b=active?.placement.rect;
  if(drag){
   const host=$('guide');
   for(const path of host.querySelectorAll('path[data-pos]'))path.setAttribute('aria-pressed',String(path.getAttribute('data-pos')===s.active));
   const mark=host.querySelector('.active-mark');
   if(mark&&b){for(const [k,v] of Object.entries({'data-pos':active.id,x:b[0],y:b[1],width:b[2]-b[0],height:b[3]-b[1]}))mark.setAttribute(k,String(v))}
  }else{
   $('guide').innerHTML='<svg viewBox="0 0 100 100" aria-label="'+esc(tr('editHint'))+'">'+a.regions.map(r=>{
    const rb=r.placement.rect,x=(rb[0]+rb[2])/2,y=(rb[1]+rb[3])/2;
    return '<path data-pos="'+r.id+'" tabindex="0" role="button" aria-pressed="'+(r.id===s.active)+'" aria-label="'+esc(tr('position')+' '+(r.index+1)+' '+r.position.char)+'" d="'+S.polyPath(r.poly)+'"/><g pointer-events="none"><circle cx="'+x+'" cy="'+Math.max(5,y-3)+'" r="2.2" fill="#f8eee3" stroke="#795f47" stroke-width=".45"/><text x="'+x+'" y="'+(Math.max(5,y-3)+.9)+'" text-anchor="middle" font-size="2.6" fill="#46372d">'+(r.index+1)+'</text></g>';
   }).join('')+(b?'<rect class="active-mark" data-pos="'+active.id+'" x="'+b[0]+'" y="'+b[1]+'" width="'+(b[2]-b[0])+'" height="'+(b[3]-b[1])+'" aria-hidden="true"/>':'')+'</svg>';
  }
 }
 $('undo').disabled=!history.length;
 syncRanges();
 updateDesignDirty();
}

function renderPanel(){
 if(tab==='style')renderStyles();
 else if(tab==='face')renderFace();
 else if(tab==='layout')renderLayouts();
 else if(tab==='finish')renderFinish();
 else renderAdvanced();
}

function render(forceText=false){
 const whole=!!s.whole;
 document.querySelector('.fields').hidden=whole;
 $('tabs').hidden=whole;
 $('wholePanel').hidden=!whole;
 syncEditor();
 for(const el of document.querySelectorAll('[data-panel]'))el.hidden=whole||el.dataset.panel!==tab;
 if(whole){
  const a=C.layered(s,G,'main');lastScene=a;
  $('art').innerHTML=a.svg;$('art').disabled=true;$('guide').hidden=true;$('moveCharacters').hidden=true;
  $('wholeTitle').textContent=s.whole.source.title===s.whole.source.sourceId?'':s.whole.source.title;
  globalThis.updateWholeSource?.();
  $('status').textContent='';$('coverageBar').hidden=true;$('pendingBar').hidden=true;warnText('');
  $('undo').disabled=!history.length;updateDesignDirty();return;
 }
 const applied=S.inscriptionText(s);
 if(forceText||renderedInscription===null||$('text').value===renderedInscription)$('text').value=applied;
 renderedInscription=applied;
 renderArt();
 renderPanel();
}

function syncEditor(){
 const whole=!!s.whole;
 $('art').setAttribute('aria-expanded',String(tab==='advanced'&&!whole&&!$('tools').hidden));
 for(const button of $('tabs').querySelectorAll('button')){
  button.setAttribute('aria-pressed',String(button.dataset.tab===tab));
  button.setAttribute('aria-controls','editor');
 }
 $('editor').setAttribute('aria-labelledby',whole?'wholePanelTitle':tab+'PanelTitle');
}

function setFullPreview(full){
 $('tools').hidden=full;
 $('expand').setAttribute('aria-pressed',String(full));
 syncEditor();
 if(!s.whole)renderArt();
}
$('expand').onclick=()=>setFullPreview(!$('tools').hidden);
$('zoom').onchange=()=>{
 $('workspace').style.setProperty('--zoom',Number($('zoom').value)/100);
};
const handle=$('resizePanel');
let resizeStart=null,panelDragged=false;
handle.onpointerdown=e=>{
 if(!e.isPrimary||e.button!==0)return;
 panelDragged=false;
 resizeStart=e.clientY;
 handle.setPointerCapture(e.pointerId);
};
handle.onpointerup=e=>{
 if(!e.isPrimary||resizeStart===null)return;
 const distance=e.clientY-resizeStart;
 resizeStart=null;
 panelDragged=Math.abs(distance)>10;
 if(panelDragged)handle.setAttribute('aria-pressed',String(distance<0));
};
handle.onpointercancel=()=>{resizeStart=null};
handle.onclick=e=>{
 if(e.detail&&panelDragged)return;
 handle.setAttribute('aria-pressed',String(handle.getAttribute('aria-pressed')!=='true'));
};
document.addEventListener('keydown',e=>{
 if(e.key!=='Escape'||e.defaultPrevented||document.querySelector('dialog[open],:popover-open'))return;
 if($('tools').hidden){
  setFullPreview(false);
  $('expand').focus();
 }else if(!$('guide').hidden){
  $('localTransforms').open=false;
  $('moveCharacters').focus();
 }
});

function setTab(k,focusPanel=false){
 if(s.whole)return;
 if($('tools').hidden)setFullPreview(false);
 if(k==='advanced'&&tab!=='advanced')$('localTransforms').open=false;
 if(k==='style'&&tab!=='style'&&C.polarity(s)==='mixed')$('individualInk').open=true;
 tab=k;
 for(const el of document.querySelectorAll('[data-panel]'))el.hidden=el.dataset.panel!==k;
 syncEditor();
 renderArt();renderPanel();
 $('editor').scrollTop=0;
 if(focusPanel)$('editor').focus({preventScroll:true});
}

function rangeFill(value,min,max){
 return 100*(value-min)/(max-min)+'%';
}
function rangeHTML(scope,key,label,min,max,step,value,unit='',mult=1){
 return '<div class="range-row"><label for="'+scope+'-'+key+'">'+esc(tr(label))+'</label><input type="range" id="'+scope+'-'+key+'" data-range="'+key+'" data-scope="'+scope+'" data-mult="'+mult+'" data-unit="'+unit+'" min="'+min+'" max="'+max+'" step="'+step+'" value="'+value+'" style="--fill:'+rangeFill(value,min,max)+'" aria-valuetext="'+esc(value+unit)+'"><output for="'+scope+'-'+key+'">'+Number(value.toFixed(2))+unit+'</output></div>';
}

function renderStyles(){
 const keys=s.positions.length>1?['red','white','mixed']:['red','white'];
 $('individualInk').hidden=s.positions.length<2;
 $('polarities').innerHTML=keys.map(k=>{const q=stateCopy();C.setPolarity(q,k);return choice('data-polarity="'+k+'"',tr(k==='red'?'reliefShort':k==='white'?'intaglioShort':'mixed'),C.layered(q,G,'pol-'+k).svg,C.polarity(s)===k)}).join('');
 $('occurrenceInk').innerHTML=s.positions.map((q,i)=>'<label class="field"><span>'+ (i+1)+' '+esc(q.char)+'</span><select data-occ-ink="'+q.id+'">'+['red','white'].map(k=>'<option value="'+k+'"'+(q.polarity===k?' selected':'')+'>'+esc(tr(k==='red'?'relief':'intaglio'))+'</option>').join('')+'</select></label>').join('');
 $('stylePresets').innerHTML=['sealie-slender','sealie-classic','sealie-bold'].map((id,i)=>{
  const trial=stateCopy();C.applyPreset(trial,id,G);
  const name=(lang==='zh'?['細筆','經典','粗筆']:['Fine','Classic','Bold'])[i];
  return choice('data-preset="'+id+'"',name,C.layered(trial,G,'stroke-'+id).svg,s.weight===trial.weight,String(trial.weight));
 }).join('');
 $('styleControls').innerHTML=rangeHTML('global','weight','weight',0,.8,.01,s.weight);
 const isConvex=C.convex(S.faceGeometry(s).poly);
 $('borders').innerHTML=C.BORDERS.map(k=>{
  const q={...s,borderKind:k,positions:s.positions.map(pos=>({...pos,glyph:null,polarity:'red'}))};
  return choice('data-border-kind="'+k+'"',tr(k+'Border'),C.layered(q,[],'brd-'+k).svg,s.borderKind===k,'',k==='double'&&!isConvex);
 }).join('');
 $('borderNote').hidden=isConvex;
 $('borderNote').textContent=isConvex?'':tr('borderLimited');
 $('borderControls').innerHTML=s.borderKind==='none'?'':rangeHTML('global','border','borderWidth',.2,3,.2,s.border);
}

function renderFace(){
 $('shapes').innerHTML=[...C.SHAPES,...(s.customOutline?['custom']:[])].map(k=>{
  const trial=stateCopy();C.setShape(trial,k);
  const preview=trial.positions.some(p=>p.glyph)?C.layered(trial,G,'shape-'+k).svg:shapeIcon(k);
  return choice('data-shape="'+k+'"',tr(k),preview,s.shape===k);
 }).join('');
 $('rects').hidden=s.shape!=='rectangle'||!!s.dimensions;
 $('widthMm').value=s.dimensions?.width??'';$('heightMm').value=s.dimensions?.height??'';
 $('dimensionsStatus').textContent='';
 $('clearDimensions').disabled=!s.dimensions;
 for(const e of $('rects').querySelectorAll('button'))e.setAttribute('aria-pressed',String(e.dataset.orientation===S.rectangleOrientation(s)));
 const a=S.faceParams(s);
 $('faceControls').innerHTML=S.faceKeys(s.shape).filter(k=>!s.dimensions||!['width','height','length','ratio'].includes(k)).map(k=>{const f=S.faceFields[k];return rangeHTML('face',k,'face'+k[0].toUpperCase()+k.slice(1),f.min,f.max,1,a[k],f.unit||'')}).join('');
 $('shapeDetails').hidden=!$('faceControls').children.length;
 $('faceReset').disabled=!S.hasFaceEdits(s);
}

function labelLayout(k){
 if(s.shape==='rectangle'&&s.positions.length===2)return tr(k==='side'?'rectAlong':'rectAcross');
 return tr(S.layoutLabel(s.shape,s.positions.length,k));
}

function renderReadingOrder(){
 const plan=S.readingPlan(s),labels={columns:'orderCol',rowsRTL:'orderRowR',rowsLTR:'orderRowL',single:'orderSingle',staggeredColumns:'orderStaggered',numbered:'orderNumbered'};
 const lobes=plan.some(q=>q.tier!==null),common=lobes&&plan.every(q=>q.kind===plan[0].kind);
 $('orderNote').innerHTML=(lobes?'<p>'+esc(tr('gourdOrder'))+'</p>':'')+(common?'<p>'+esc(tr(labels[plan[0].kind]))+'</p>':'')+plan.map(q=>{
  const title=q.tier===null?'':'<strong>'+esc(tr(q.tier===0?'upperLobe':'lowerLobe'))+'</strong> ';
  const sequence=q.groups.map(group=>group.map(n=>n+' '+s.positions[n-1].char).join(lang==='zh'?'、':', ')).join(' / ');
  const description=common?'':'<p>'+title+esc(tr(labels[q.kind]))+'</p>';
  return '<div class="order-tier">'+description+'<p class="order-sequence">'+(common?title:esc(tr(q.kind==='numbered'?'orderSequence':'orderGroups'))+' / ')+esc(sequence)+'</p></div>';
 }).join('');
 const host=$('orderPreview'),show=$('showOrder').checked;
 host.hidden=!show;
 if(!show||!lastScene){host.innerHTML='';if(lastScene)$('art').innerHTML=lastScene.svg;return}
 const marks=lastScene.regions.map(r=>{
  const [l,t,b,z]=r.placement.rect,x=(l+b)/2,y=(t+z)/2;
  return '<g data-order-marker="'+(r.index+1)+'"><circle cx="'+x+'" cy="'+y+'" r="3.5" fill="#fff" stroke="#255c9d" stroke-width=".65"/><text x="'+x+'" y="'+(y+1.15)+'" text-anchor="middle" font-size="3.4" font-weight="600" fill="#255c9d">'+(r.index+1)+'</text></g>';
 }).join('');
 // UI-only copy. Neither scene state nor the generated artwork is modified.
 const numbered=lastScene.svg.replace('</svg>','<g aria-hidden="true" pointer-events="none">'+marks+'</g></svg>');
 $('art').innerHTML=numbered;
 host.innerHTML=numbered.replaceAll('main-','order-preview-');
 host.setAttribute('aria-label',tr('orderPreview'));
}
$('showOrder').addEventListener('change',renderReadingOrder);

function renderLayouts(){
 $('layouts').innerHTML=S.selectableModes(s).map(k=>choice('data-layout="'+k+'"',labelLayout(k),C.layered({...s,layout:k},G,'lay-'+k).svg,s.layout===k)).join('');
 $('contourNote').hidden=!S.availableModes(s).includes('embrace');
 $('order').value=s.orderExplicit?s.order:'auto';

 $('adaptiveFit').hidden=['embrace','flow'].includes(s.layout);
 $('adaptiveFit').setAttribute('aria-pressed',String(s.fitVersion==='affine1'));
 $('quickLayoutControls').innerHTML=
  rangeHTML('global','gap','spacing',0,3,.2,s.gap)+
  rangeHTML('global','curveFit','fit',0,100,5,s.curveFit*100,'%',100);
 if(s.shape==='square'){
  if(s.dividerX!=null&&['side','quarter'].includes(s.layout))$('quickLayoutControls').innerHTML+=rangeHTML('global','dividerX','dividerX',0,3,.1,s.dividerX);
  if(s.dividerY!=null&&['stack','quarter'].includes(s.layout))$('quickLayoutControls').innerHTML+=rangeHTML('global','dividerY','dividerY',0,3,.1,s.dividerY);
 }
 $('layoutControls').innerHTML=
  rangeHTML('global','splitX','splitX',32,68,1,s.splitX*100,'%',100)+
  rangeHTML('global','splitY','splitY',32,68,1,s.splitY*100,'%',100);
}
function renderFinish(){
 const effects=C.wearSettings(s);
 $('finishControls').innerHTML=
  rangeHTML('global','borderVariation','irregular',0,100,5,s.borderVariation*100,'%',100)+
  rangeHTML('global','wear','wear',0,100,5,s.wear*100,'%',100)+
  '<h3>'+esc(tr('wearEffects'))+'</h3><p class="hint">'+esc(tr('wearHint'))+'</p>'+
  rangeHTML('wear','intensity','wearIntensity',0,100,5,effects.intensity*100,'%',100)+
  rangeHTML('wear','edge','edgeWear',0,100,5,effects.edge*100,'%',100)+
  rangeHTML('wear','chips','wearChips',0,100,5,effects.chips*100,'%',100)+
  rangeHTML('wear','cracks','wearCracks',0,100,5,effects.cracks*100,'%',100);
}

let fontChoiceSerial=0,fontChoiceText=null,fontChoiceUser=null,fontChoiceBusy=false,fontChoicePartial=false;
function paintFontChoices(cur){
 const ref=fontRef();
 $('fontFamilies').innerHTML=availableFamilies().map(f=>{
  const forms=s.positions.map(q=>familyOptions(f,q)[0]||null),count=forms.filter(Boolean).length;
  const trial=stateCopy();C.applyFont(trial,f,forms);
  return choice('data-font-family="'+esc(familyId(f))+'"',familyName(f),C.layered(trial,G,'family-'+f.key).svg,!!ref&&familyId(ref)===familyId(f),count+'/'+forms.length,!count);
 }).join('');
 const options=familyOptions(ref,cur);
 $('altBlock').hidden=options.length<2;
 $('altForms').innerHTML=options.map((item,i)=>choice('data-font-choice="'+esc(item.id)+'"',item.character+' '+tr('formN')+' '+(i+1),formIcon(item),cur.glyph===item.id)).join('');
 $('fontChoiceStatus').textContent=fontChoicePartial?(lang==='zh'?'部分字型無法載入。':'Some fonts could not load.'):'';
}
function renderFontChoices(cur){
 const text=S.inscriptionText(s);
 if(fontChoiceText===text&&fontChoiceUser===userFont){
  if(!fontChoiceBusy)paintFontChoices(cur);
  return;
 }
 fontChoiceText=text;fontChoiceUser=userFont;
 const serial=++fontChoiceSerial,chars=s.positions.map(q=>q.char);
 fontChoiceBusy=true;fontChoicePartial=false;
 $('fontFamilies').innerHTML='';$('altForms').innerHTML='';
 $('fontChoiceStatus').textContent=lang==='zh'?'載入可用字型…':'Loading available fonts…';
 Promise.allSettled(availableFamilies().map(ref=>prepareFont(ref,chars))).then(results=>{
  if(serial!==fontChoiceSerial)return;
  fontChoiceBusy=false;fontChoicePartial=results.some(r=>r.status==='rejected');
  if(!s.whole&&tab==='advanced')paintFontChoices(p());
 });
}

function quickFormLabels(form){
 const title=form.sourceRecord.source.title,context=form.character+(title?' ('+title+')':'');
 return {
  apply:(lang==='zh'?'套用歷史字形：':'Apply historical form for ')+context,
  info:(lang==='zh'?'來源詳細資料：':'Source details for ')+context
 };
}
function quickFormCard(form,selected){
 const labels=quickFormLabels(form),id=esc(form.id);
 return '<article class="historical-card quick-form-card"><button type="button" class="historical-tile quick-form" data-source-form="'+id+'" aria-label="'+esc(labels.apply)+'" aria-pressed="'+selected+'">'+
  '<span class="tile-head"><span class="tile-reading">'+esc(form.character)+'</span><span class="tile-check" aria-hidden="true">✓</span></span><span class="mini">'+formIcon(form)+'</span></button>'+
  '<button type="button" class="historical-source" data-quick-info="'+id+'" aria-label="'+esc(labels.info)+'"><span aria-hidden="true">i</span></button></article>';
}
function renderQuickForms(cur){
 // The registry keeps built-in, applied and reopened source snapshots by
 // exact form identity. Occurrences of the same character share this list.
 const forms=G.filter(g=>g.sourceRecord&&Traditional.readings(cur.char).includes(g.character)),host=$('sourceCards');
 const existing=[...host.querySelectorAll('[data-source-form]')];
 let start=existing.length;
 if(start>forms.length||existing.some((button,i)=>button.dataset.sourceForm!==forms[i]?.id)){
  host.replaceChildren();start=0;
 }
 host.insertAdjacentHTML('beforeend',forms.slice(start).map(form=>quickFormCard(form,form.id===cur.glyph)).join(''));
 for(const [i,button] of [...host.querySelectorAll('[data-source-form]')].entries()){
  const form=forms[i],labels=quickFormLabels(form);
  button.setAttribute('aria-pressed',String(form.id===cur.glyph));
  button.setAttribute('aria-label',labels.apply);
  button.parentElement.querySelector('[data-quick-info]').setAttribute('aria-label',labels.info);
 }
 host.setAttribute('aria-label',lang==='zh'?'歷史字形快速選擇':'Historical forms quick access');
 host.hidden=!forms.length;
}
function renderCustomForms(cur){
 const custom=G.filter(form=>form.customRecord&&Traditional.readings(cur.char).includes(form.character));
 $('customFormBlock').hidden=!custom.length;
 $('customForms').innerHTML=custom.map((form,i)=>choice('data-custom-form="'+form.id+'"',form.character+' '+(i+1),formIcon(form),form.id===cur.glyph)).join('');
}
function renderAdvanced(){
 $('positions').innerHTML=s.positions.map((q,i)=>{
  const hasAlts=familyOptions(fontRef(),q).length>1;
  return '<button type="button" data-pos="'+q.id+'" class="'+(q.glyph?'':'empty')+'" aria-pressed="'+(q.id===s.active)+'" aria-label="'+esc(tr('position')+' '+(i+1)+' '+q.char)+'"><small>'+(i+1)+'</small>'+esc(q.char)+(hasAlts?'<span class="alt-dot" aria-hidden="true"></span>':'')+'</button>';
 }).join('');
 const cur=p(),curGlyph=g();
 $('selected').textContent=`${tr('position')} ${s.positions.indexOf(cur)+1} / ${s.positions.length} / ${cur.char}${curGlyph?' — '+glyphSourceName(curGlyph):''}`;

 if(cur.resolved)$('selected').textContent+=(lang==='zh'?'（使用繁體字 '+cur.resolved+'）':' (using traditional '+cur.resolved+')');
 renderFontChoices(cur);
 $('positionControls').innerHTML=
  rangeHTML('pos','weightOffset','characterWeight',-4,2,.1,cur.weightOffset??0)+
  rangeHTML('pos','scale','proportionalSize',45,130,1,cur.scale*100,'%',100)+
  '<div class="button-row size-actions"><button id="stretchToggle" class="quiet" type="button" aria-pressed="'+!!cur.stretchUnlocked+'">'+esc(tr(cur.stretchUnlocked?'lockStretch':'unlockStretch'))+'</button><button id="positionSizeReset" type="button" class="quiet">'+esc(tr('resetSize'))+'</button></div>'+
  (cur.stretchUnlocked?'<p class="hint">'+esc(tr('stretchHint'))+'</p>'+rangeHTML('pos','stretchX','characterWidth',65,135,1,(cur.stretchX??1)*100,'%',100)+rangeHTML('pos','stretchY','characterHeight',65,135,1,(cur.stretchY??1)*100,'%',100):'')+
  rangeHTML('pos','rotation','rotate',-18,18,1,cur.rotation,'°')+
  rangeHTML('pos','dx','moveX',-1,1,.1,cur.dx)+
  rangeHTML('pos','dy','moveY',-1,1,.1,cur.dy)+
  (s.shape==='gourd'&&s.positions.length>1?rangeHTML('pos','lobeFill','lobeFill',0,100,1,(cur.lobeFill??s.curveFit)*100,'%',100):'');
 $('autoForm').disabled=!fontRef()||(!C.pinned(cur)&&cur.sealieCp==null);
 renderCustomForms(cur);
 renderQuickForms(cur);
 $('source').disabled=!curGlyph&&!cur.pendingFont;
 globalThis.updateHistoricalGrid?.();
}

function rangeValue(d){
 const k=d.range;
 if(d.scope==='face')return S.faceParams(s)[k];
 if(d.scope==='wear')return C.wearSettings(s)[k];
 if(d.scope!=='pos')return s[k];
 if(k==='lobeFill')return p()[k]??s.curveFit;
 if(k==='weightOffset')return p()[k]??0;
 if(k==='stretchX'||k==='stretchY')return p()[k]??1;
 return p()[k];
}
function syncRanges(){
 for(const el of document.querySelectorAll('input[data-range]')){
  const d=el.dataset,x=rangeValue(d);
  if(x==null)continue;
  const val=Number((x*Number(d.mult)).toFixed(3));
  el.value=val;el.setAttribute('aria-valuetext',val+d.unit);
  el.style.setProperty('--fill',rangeFill(el.valueAsNumber,el.min,el.max));
  el.parentElement.querySelector('output').textContent=val+d.unit;
 }
 $('faceReset').disabled=!S.hasFaceEdits(s);
}

function setRange(e){
 const el=e.target,d=el.dataset;if(!d.range)return;
 const v=Number(el.value)/Number(d.mult),key=d.scope+':'+d.range;
 if(v===rangeValue(d))return;
 if(gesture!==key){record('adjust');gesture=key}
 if(d.scope==='face'){
  const res=S.setFace(s,{[d.range]:v});
  if(!res.ok){warnText(tr('invalidShape'));syncRanges();return}
 }else if(d.scope==='wear'){
  s.wearEffects={...C.wearSettings(s),[d.range]:v};
 }else{
  (d.scope==='pos'?p():s)[d.range]=v;
 }
 renderArt();
}
function finishRange(e){
 if(!e.target.dataset.range)return;
 const id=e.target.id,focused=document.activeElement===e.target;
 gesture=null;renderPanel();
 if(focused)$(id)?.focus({preventScroll:true});
}
document.addEventListener('input',setRange);
document.addEventListener('change',finishRange);

$('styleReset').onclick=()=>action('ink reset',()=>{
 const preset=C.getPreset('sealie-classic');
 C.applyPreset(s,preset.id,G);
 C.setPolarity(s,preset.polarity);
 s.borderKind=preset.borderKind;
 s.border=preset.border;
});
$('stylePresets').onclick=e=>{
 const id=getCard(e,'preset');
 if(!id)return;
 action('stroke weight',()=>C.applyPreset(s,id,G));
 restore('stylePresets','[data-preset="'+id+'"]');
};
$('coverageFonts').onclick=()=>{setTab('advanced',true);$('fontFamilyBlock').scrollIntoView({block:'nearest'})};
$('fontFamilies').onclick=e=>{
 const id=getCard(e,'font-family'),ref=availableFamilies().find(f=>familyId(f)===id);
 if(ref)applyFontChoice(ref);
};
$('altForms').onclick=e=>{
 const id=getCard(e,'font-choice'),cur=p(),hit=familyOptions(fontRef(),cur).find(g=>g.id===id);
 if(hit&&cur.glyph!==id)action('font variant',()=>{delete cur.sealieCp;C.assign(cur,hit,false)});
};

$('sourceCards').onclick=e=>{
 const infoId=getCard(e,'quick-info'),id=infoId||getCard(e,'source-form');
 const form=G.find(g=>g.id===id&&g.sourceRecord&&Traditional.readings(p()?.char).includes(g.character));
 if(!form)return;
 if(infoId){globalThis.showSourceDetails?.(form.sourceRecord.source,form.character,form.sourceRecord.readingStatus);return}
 if(p().glyph!==id)action('source form',()=>C.choose(s,G,id));
};
$('coverageSource').onclick=()=>{
 const missing=s.positions.find(q=>!q.glyph&&!q.pendingFont&&/^\p{Script=Han}$/u.test(q.char));
 if(missing)s.active=missing.id;
 setTab('advanced',true);$('makerHistorical').scrollIntoView({block:'nearest'});
};
$('coverageEdit').onclick=()=>{
 if($('tools').hidden)setFullPreview(false);
 $('text').focus();
};

// Tabs, Face, Layout, Finish, Undo
$('tabs').onclick=e=>{
 const k=getCard(e,'tab');if(!k)return;
 setTab(k,e.detail===0);
};
$('art').onclick=e=>{
 if(s.whole)return;
 if(e?.detail>0&&lastScene){
  try{
   const matrix=$('art').querySelector('svg').getScreenCTM();
   const q=new DOMPoint(e.clientX,e.clientY).matrixTransform(matrix.inverse());
   const r=lastScene.regions.find(reg=>S.inPoly([q.x,q.y],reg.poly));
   if(r)s.active=r.id;
  }catch{}
 }
 openMovement();
};
function openMovement(){
 setTab('advanced');$('localTransforms').open=true;renderArt();
 $('localTransforms').scrollIntoView({block:'start'});
 $('guide').querySelector('[data-pos="'+s.active+'"]')?.focus({preventScroll:true});
}
$('moveCharacters').onclick=()=>{
 if($('guide').hidden)openMovement();
 else{
  $('localTransforms').open=false;
  renderArt();
  $('moveCharacters').focus();
 }
};
function restoreEdit(from,to){
 const entry=from.at(-1);
 if(!entry||drag)return;
 loadSerial++;
 S.remember(s,to,entry.label);
 const changingDocument=entry.baseline!==undefined;
 if(changingDocument)rememberDocument(to);
 // Position IDs are scoped to a document. Only edits within one seal share a counter.
 if(changingDocument||s.whole||entry.state.whole){
  from.pop();
  s=C.clone(entry.state);
 }else S.undo(s,from);
 gesture=null;statusNote='';
 $('saveConfirmation').hidden=true;
 $('saveQuickStatus').hidden=true;
 if(changingDocument){
  replaceSources(entry.sources);
  designBaseline=entry.baseline;
  savedSeals.restore(entry.seal,entry.templateIds);
 }
 render(true);
 $('redo').disabled=!redoHistory.length;
 if(!s.whole&&entry.draft!==undefined){$('text').value=entry.draft;updateDesignDirty()}
}
$('undo').onclick=()=>restoreEdit(history,redoHistory);
$('redo').onclick=()=>restoreEdit(redoHistory,history);
let customSerial=0,customImage=null,customPoints=null,customMessage='',customTimer=null;
function showCustomMessage(key){customMessage=key;$('customStatus').textContent=key?tr(key):''}
function clearCustom(){
 clearTimeout(customTimer);customImage=null;customPoints=null;$('customFile').value='';$('customThreshold').value='65';
 $('customComparison').hidden=true;$('customThresholdRow').hidden=true;$('customApply').disabled=true;
 $('customPreview').querySelector('path').removeAttribute('d');showCustomMessage('');
}
function traceCustom(){
 customPoints=null;$('customApply').disabled=true;$('customPreview').querySelector('path').removeAttribute('d');
 if(!customImage)return;
 try{
  const points=OutlineImport.trace(customImage,Number($('customThreshold').value));
  const trial=stateCopy();C.setCustomOutline(trial,points);
  customPoints=points;$('customPreview').querySelector('path').setAttribute('d',S.polyPath(S.faceGeometry(trial).poly));
  $('customApply').disabled=false;showCustomMessage('customReady');
 }catch(error){
  showCustomMessage({'no-outline':'customNoOutline',multiple:'customMultiple','complex-outline':'customComplex','invalid-outline':'customDimensions'}[error.message]||'customInvalid');
 }
}
$('customOpen').onclick=()=>{customSerial++;clearCustom();$('customDialog').showModal();$('customFile').focus()};
$('customClose').onclick=()=>$('customDialog').close();
$('customDialog').addEventListener('close',()=>{if($('customDialog').open)return;customSerial++;clearCustom();$('customOpen').focus()});
$('customFile').onchange=async()=>{
 const serial=++customSerial,file=$('customFile').files?.[0];
 clearTimeout(customTimer);customImage=null;customPoints=null;$('customApply').disabled=true;
 $('customComparison').hidden=true;$('customThresholdRow').hidden=true;$('customThreshold').value='65';
 $('customPreview').querySelector('path').removeAttribute('d');showCustomMessage(file?'customLoading':'');
 if(!file)return;
 try{
  const pixels=await OutlineImport.locallyDecode(file);
  if(serial!==customSerial||!$('customDialog').open)return;
  customImage=pixels;const canvas=$('customOriginal');canvas.width=pixels.width;canvas.height=pixels.height;
  canvas.getContext('2d').putImageData(pixels,0,0);$('customComparison').hidden=false;$('customThresholdRow').hidden=false;traceCustom();
 }catch(error){if(serial===customSerial&&$('customDialog').open)showCustomMessage(error.message==='unsupported-svg'?'customSvgUnsupported':'customInvalid')}
};
$('customThreshold').oninput=()=>{
 clearTimeout(customTimer);customPoints=null;$('customApply').disabled=true;
 customTimer=setTimeout(traceCustom,80);
};
$('customApply').onclick=()=>{
 if(!customPoints)return;
 const points=customPoints;const trial=stateCopy();
 try{C.setCustomOutline(trial,points)}catch{showCustomMessage('customDimensions');return}
 action('custom outline',()=>C.setCustomOutline(s,points));$('customDialog').close();
};
$('shapes').onclick=e=>{const k=getCard(e,'shape');if(k&&k!==s.shape){action('shape',()=>C.setShape(s,k));restore('shapes','[data-shape="'+k+'"]')}};
$('rects').onclick=e=>{const k=getCard(e,'orientation');if(k&&k!==S.rectangleOrientation(s))action('orientation',()=>S.setRectangleOrientation(s,k))};
$('faceReset').onclick=()=>{if(S.hasFaceEdits(s))action('face reset',()=>S.resetFace(s))};
$('layouts').onclick=e=>{const k=getCard(e,'layout');if(k&&k!==s.layout){action('layout',()=>C.setLayout(s,k));restore('layouts','[data-layout="'+k+'"]')}};
$('order').onchange=e=>{action('order',()=>{s.orderExplicit=e.target.value!=='auto';s.order=s.orderExplicit?e.target.value:S.suggestedOrder(S.inscriptionText(s))});$('order').focus()};
$('adaptiveFit').onclick=()=>action('fit mode',()=>{s.fitVersion=s.fitVersion==='affine1'?'legacy':'affine1'});
$('layoutReset').onclick=()=>action('layout reset',()=>{s.splitX=.5;s.splitY=.5;s.gap=1;s.curveFit=.72;s.fitVersion='affine1'});
$('polarities').onclick=e=>{const k=getCard(e,'polarity');if(k&&k!==C.polarity(s)){action('polarity',()=>C.setPolarity(s,k));if(k==='mixed')$('individualInk').open=true;restore('polarities','[data-polarity="'+k+'"]')}};
$('borders').onclick=e=>{const k=getCard(e,'border-kind');if(k&&k!==s.borderKind){action('border',()=>s.borderKind=k);restore('borders','[data-border-kind="'+k+'"]')}};
$('variation').onclick=()=>action('texture',()=>{s.borderSeed++;s.wearSeed++});
$('finishReset').onclick=()=>action('finish reset',()=>{
 const pr=C.getPreset(s.preset)||C.PRESETS[0];
 s.borderVariation=pr.borderVariation;s.wear=pr.wear;s.borderSeed=1;s.wearSeed=17;delete s.wearEffects;
});
$('positions').onclick=e=>{const id=getCard(e,'pos');if(id&&id!==s.active){s.active=id;renderArt();renderAdvanced()}};
$('positionReset').onclick=()=>action('position reset',()=>C.resetPlacement(p()));
$('positionControls').onclick=e=>{
 if(e.target.id==='stretchToggle'){action('stretch lock',()=>p().stretchUnlocked=!p().stretchUnlocked);$('stretchToggle').focus({preventScroll:true})}
 if(e.target.id==='positionSizeReset'){action('size reset',()=>C.resetSize(p()));$('positionSizeReset').focus({preventScroll:true})}
};
$('occurrenceInk').onchange=e=>{
 const id=e.target.dataset.occInk,q=s.positions.find(q=>q.id===id),value=e.target.value;
 if(q&&q.polarity!==value&&['red','white'].includes(value)){action('character ink',()=>q.polarity=value);restore('occurrenceInk','[data-occ-ink="'+id+'"]')}
};
$('dimensionsForm').addEventListener('keydown',e=>{if(e.key==='Enter'&&e.target.matches('input')){e.preventDefault();$('dimensionsForm').requestSubmit()}});
$('dimensionsForm').onsubmit=e=>{
 e.preventDefault();
 const values=[$('widthMm').value.trim(),$('heightMm').value.trim()];
 const [width,height]=values.map(Number);
 if(!values.every(v=>/^\d+(?:\.\d+)?$/.test(v))||!S.validDimensions(width,height)){
  $('dimensionsStatus').textContent=lang==='zh'?'尺寸須為 1 至 500 毫米，長寬比不得超過 10:1。':'Enter 1–500 mm for each dimension, with a ratio up to 10:1.';return;
 }
 const trial=stateCopy(),result=S.setDimensions(trial,width,height);
 if(!result.ok){$('dimensionsStatus').textContent=tr('invalidShape');return}
 if(result.changed)action('dimensions',()=>s.dimensions=trial.dimensions);
 $('dimensionsStatus').textContent='';
};
$('clearDimensions').onclick=()=>{if(s.dimensions)action('clear dimensions',()=>delete s.dimensions);$('dimensionsStatus').textContent=''};
$('autoForm').onclick=async()=>{
 const serial=++loadSerial,id=p().id;
 try{
  await prepareFont(fontRef(),[p().char]);
  if(serial!==loadSerial||id!==p().id)return;
  action('reset form',()=>{const cur=p();delete cur.sealieCp;C.assign(cur,resolvePositionGlyph(cur),true)});
 }catch(err){warnText(String(err.message||err))}
};

// Direct drag & keyboard arrow nudging on preview guide
function guideMapping(){
 const svg=$('guide').querySelector('svg');if(!svg)return null;
 try{const inv=svg.getScreenCTM()?.inverse();if(inv){const probe=new DOMPoint(0,0).matrixTransform(inv);if(Number.isFinite(probe.x)&&Number.isFinite(probe.y))return e=>new DOMPoint(e.clientX,e.clientY).matrixTransform(inv)}}catch{}
 const b=svg.getBoundingClientRect(),n=Math.min(b.width,b.height);if(!(n>0))return null;
 const x=b.left+(b.width-n)/2,y=b.top+(b.height-n)/2;
 return e=>({x:(e.clientX-x)*100/n,y:(e.clientY-y)*100/n});
}
function clampRound(x){return Math.round(S.clamp(x,-1,1)*10)/10}
function startDrag(e,mouse=false){
 if(tab!=='advanced'||!$('localTransforms').open||drag||e.isPrimary===false||e.button!=null&&e.button!==0)return;
 const map=guideMapping();if(!map)return;
 const q=map(e);if(!Number.isFinite(q.x)||!Number.isFinite(q.y))return;
 const id=getCard(e,'pos')||lastScene.regions.find(r=>S.inPoly([q.x,q.y],r.poly))?.id;
 const r=lastScene.regions.find(reg=>reg.id===id);if(!r)return;
 e.preventDefault();const b=S.bounds(r.poly);s.active=id;
 drag={id,map,point:q,dx:p().dx,dy:p().dy,w:b[2]-b[0],h:b[3]-b[1],changed:false,pointer:mouse?null:e.pointerId,pointerType:mouse?'mouse':e.pointerType||'mouse'};
 if(!mouse){try{$('guide').setPointerCapture(e.pointerId)}catch{}}
 renderArt();renderAdvanced();
}
function matchingDrag(e,mouse=false){return drag&&(mouse?drag.pointerType==='mouse':drag.pointer===e.pointerId)}
function moveDrag(e,mouse=false){
 if(!matchingDrag(e,mouse)||s.active!==drag.id)return;
 const q=drag.map(e);if(!Number.isFinite(q.x)||!Number.isFinite(q.y))return;
 const dx=clampRound(drag.dx+(q.x-drag.point.x)*3/drag.w),dy=clampRound(drag.dy+(q.y-drag.point.y)*3/drag.h);
 if(dx===p().dx&&dy===p().dy)return;
 if(!drag.changed){S.remember(s,history,'drag');drag.changed=true}
 p().dx=dx;p().dy=dy;renderArt();
}
function finishDrag(e,mouse=false,cancel=false){
 if(!matchingDrag(e,mouse))return;
 if(!cancel&&Number.isFinite(e.clientX)&&Number.isFinite(e.clientY))moveDrag(e,mouse);
 const d=drag;drag=null;
 if(d.pointer!=null)try{if($('guide').hasPointerCapture?.(d.pointer))$('guide').releasePointerCapture(d.pointer)}catch{}
 if(d.changed){
  if(cancel)S.undo(s,history);
  else markEdited();
 }
 render();restore('guide','path[data-pos="'+d.id+'"]');
}
$('localTransforms').addEventListener('toggle',()=>{
 if(tab!=='advanced'||s.whole)return;
 if(drag&&!$('localTransforms').open){const d=drag;finishDrag({pointerId:d.pointer},d.pointer===null)}
 else{
  const focused=$('guide').contains(document.activeElement);
  renderArt();
  if(focused)restore('guide','path[data-pos="'+s.active+'"]');
 }
});
const guide=$('guide');
guide.addEventListener('pointerdown',e=>startDrag(e));
guide.addEventListener('mousedown',e=>startDrag(e,true));
for(const target of [guide,window]){
 target.addEventListener('pointermove',e=>moveDrag(e));
 target.addEventListener('pointerup',e=>finishDrag(e));
 target.addEventListener('pointercancel',e=>finishDrag(e,false,true));
 target.addEventListener('mousemove',e=>{if(drag?.pointerType==='mouse'&&e.buttons===0)finishDrag({pointerId:drag.pointer},true);else moveDrag(e,true)});
 target.addEventListener('mouseup',e=>finishDrag(e,true));
}
window.addEventListener('blur',()=>{if(drag){const d=drag;finishDrag({pointerId:d.pointer},d.pointer===null,true)}});
guide.addEventListener('keydown',e=>{
 const id=getCard(e,'pos');if(!id)return;
 if(e.key==='Enter'||e.key===' '){e.preventDefault();s.active=id;renderArt();renderAdvanced();restore('guide','[data-pos="'+id+'"]');return}
 const moves={ArrowLeft:[-.1,0],ArrowRight:[.1,0],ArrowUp:[0,-.1],ArrowDown:[0,.1]};
 if(moves[e.key]){e.preventDefault();s.active=id;action('nudge',()=>{p().dx=clampRound(p().dx+moves[e.key][0]);p().dy=clampRound(p().dy+moves[e.key][1])});restore('guide','[data-pos="'+id+'"]')}
});

// Inscription change & repeat-match preservation
async function commitInscription(plan,map,replaceTemplate=false){
 const serial=++loadSerial;
 try{
  await prepareFont(fontRef(),plan.tokens);
  if(serial!==loadSerial)return;
  const trial=C.clone(s);
  C.setText(trial,plan,map,G,replaceTemplate);
  if(S.wordRows(trial)&&S.availableModes(trial).includes('wide')&&!trial.layoutPrefs[trial.shape+':'+trial.positions.length])trial.layout='wide';
  syncUnpinnedPositions(trial,true);
  record('inscription');
  s=trial;
  statusNote='';
  if($('matchDialog').open)$('matchDialog').close();
  render(true);
 }catch(err){
  if(serial===loadSerial)warnText(String(err.message||err));
 }
}

function changeText(text){
 try{
  const plan=S.planInscription(s,text);
  if(plan.tokens.join('')===s.positions.map(q=>q.char).join('')){
   if(plan.text!==S.inscriptionText(s)){
    action('inscription',()=>{
     s.inscriptionText=plan.text;
     if(!s.orderExplicit)s.order=S.suggestedOrder(plan.text);
     if(S.wordRows(s)&&S.availableModes(s).includes('wide'))s.layout='wide';
    });
   }else $('text').value=S.inscriptionText(s);
   return;
  }
  if(s.positions.some(q=>savedSeals.templateIds()?.has(q.id))){
   const fresh=S.planInscription({positions:[]},text);
   return commitInscription(fresh,fresh.forced,true);
  }
  const removedEdited=s.positions.some(q=>!Object.values(plan.forced).includes(q.id)&&C.editedOccurrence(q));
  if(!plan.ambiguous.length&&!removedEdited)return commitInscription(plan,plan.forced);
  pending=plan;choices={};renderMatches();$('matchDialog').showModal();
  $(plan.ambiguous.length?'matchApply':'matchCancel').focus();
 }catch(e){
  warnText(e.message==='selector'?tr('unsupportedChars'):tr('invalidText'));
 }
}

$('inscription').addEventListener('submit',e=>{e.preventDefault();changeText($('text').value)});
$('examples').onclick=e=>{
 const sample=getCard(e,'sample');
 if(!sample)return;
 $('examples').hidePopover();
 changeText(sample);
};

function matchLabel(id){
 if(id===null)return tr('newPosition');
 const q=S.position(s,id);
 return `#${s.positions.indexOf(q)+1} ${q.char}${C.editedOccurrence(q)?' / '+tr('edited'):''}`;
}
function renderMatches(){
 if(!pending)return;
 suggestion=S.suggestMatches(pending,choices,s.positions);
 const preview={...s,positions:pending.tokens.map(char=>({char}))};
 $('matchCards').innerHTML=suggestion?pending.tokens.map((c,i)=>{
  const old=S.position(s,suggestion[i]);
  const q=old?G.find(x=>x.id===old.glyph):resolvePositionGlyph(preview.positions[i],preview);
  return '<div class="match-card">'+formIcon(q)+'<strong>'+esc((i+1)+' '+c)+'</strong><small>'+esc(old?tr('keep')+' #'+(s.positions.indexOf(old)+1):tr('newPosition'))+'</small></div>';
 }).join(''):'';
 const removed=s.positions.filter(q=>!Object.values(suggestion||{}).includes(q.id));
 $('matchRemoved').hidden=!removed.length;
 $('matchRemoved').textContent=removed.length?tr('removed')+' '+removed.map(q=>matchLabel(q.id)).join(', '):'';
 $('matchChoices').innerHTML=pending.ambiguous.map(i=>'<label class="match-row"><span>'+esc((i+1)+' '+pending.tokens[i])+'</span><select data-match="'+i+'"><option value="">'+esc(tr('matchAuto')+': '+matchLabel(suggestion?.[i]??null))+'</option>'+S.matchOptions(pending,choices,i).map(id=>'<option value="'+(id??'new')+'"'+(Object.hasOwn(choices,i)&&choices[i]===id?' selected':'')+'>'+esc(matchLabel(id))+'</option>').join('')+'</select></label>').join('');
 $('matchApply').disabled=!suggestion;
}
$('matchChoices').onchange=e=>{
 const k=e.target.dataset.match;if(k==null)return;
 const v=e.target.value;if(!v)delete choices[k];else choices[k]=v==='new'?null:v;
 renderMatches();restore('matchChoices','[data-match="'+k+'"]');
};
$('matchReset').onclick=()=>{choices={};renderMatches()};
$('matchApply').onclick=()=>{if(pending&&suggestion)commitInscription(pending,suggestion)};
$('matchCancel').onclick=$('matchClose').onclick=()=>{statusNote='editCancelled';$('matchDialog').close()};
$('matchDialog').addEventListener('close',()=>{
 const cancelled=!!pending;
 pending=null;choices={};
 if(cancelled){$('text').value=S.inscriptionText(s);renderArt()}
 $('text').focus();
 $('text').scrollIntoView({block:'nearest'});
});

// Custom local font modal (strict in-memory parsing + hash-checked design restoration)
function openFontDialog(){renderFontDialog();$('fontDialog').showModal();$('fontClose').focus()}
function fontCoverageList(){return userFont?.ok?s.positions.map(q=>familyOptions({key:'local',file:userFont.file},q)[0]||null):[]}
function renderFontDialog(){
 $('fontSelection').textContent=S.inscriptionText(s);
 $('fontActions').hidden=!userFont?.ok;
 if(userFont?.ok){
  const results=fontCoverageList();
  $('fontCoverage').textContent=(userFont.font.metadata.fullName||userFont.file.name)+' / '+results.filter(Boolean).length+'/'+results.length;
  $('fontAll').disabled=!results.some(Boolean);
 }else $('fontCoverage').textContent=tr('noFont');
}
$('fontPositionOpen').onclick=$('pendingReselect').onclick=openFontDialog;

$('fontClose').onclick=()=>$('fontDialog').close();
$('fontFile').onchange=async()=>{
 const file=$('fontFile').files?.[0];if(!file)return;
 const serial=++fontLoadSerial;
 userFont=null;$('fontResult').textContent='';$('fontStatus').textContent=lang==='zh'?'讀取中…':'Reading file…';
 renderFontDialog();
 try{
  if(file.size>100*1024*1024)throw Error('Font file is larger than 100 MiB.');
  const bytes=await file.arrayBuffer();
  let sha256=null;
  if(globalThis.crypto?.subtle){
   const d=await crypto.subtle.digest('SHA-256',bytes);
   sha256=Array.from(new Uint8Array(d),v=>v.toString(16).padStart(2,'0')).join('');
  }
  if(serial!==fontLoadSerial)return;
  const bundledDefault=s.positions.some(q=>q.pendingFont?.bundled&&q.pendingFont.file.sha256===sha256);
  let loaded=F.load(bytes,{name:file.name,size:file.size,lastModified:file.lastModified,sha256,bundledDefault});
  if(!loaded.ok&&loaded.code==='UNSUPPORTED_CFF_OUTLINES'){
   if(file.size>30*1024*1024){$('fontStatus').textContent=lang==='zh'?'CFF 字型檔須小於 30 MiB。':'Choose a CFF font file of 30 MiB or less.';return}
   try{loaded=await loadCustomCff(bytes,{name:file.name,size:file.size,lastModified:file.lastModified,sha256,bundledDefault},s.positions.flatMap(q=>Traditional.readings(q.char)),s.positions.filter(q=>q.pendingFont?.file.sha256===sha256).map(q=>q.pendingFont.scalar))}
   catch{$('fontStatus').textContent=lang==='zh'?'無法解碼 CFF 字型。啟動含 fontTools 的本機伺服器後重試。':'CFF extraction unavailable. Start the local server with fontTools and try again.';return}
   if(serial!==fontLoadSerial)return;
  }
  if(!loaded.ok){
   $('fontStatus').textContent=loaded.code==='UNSUPPORTED_VARIABLE_FONT'?tr('fontVariable'):loaded.code==='UNSUPPORTED_CFF_OUTLINES'?(lang==='zh'?'無法解碼 CFF 字型。啟動含 fontTools 的本機伺服器後重試。':'CFF extraction unavailable. Start the local server with fontTools and try again.'):tr('fontUnreadable');
   renderFontDialog();return;
  }
  userFont=loaded;
  localFonts.set(loaded.file.sha256,loaded);
  if(tab==='advanced'&&!s.whole)renderFontChoices(p());
  $('fontStatus').textContent=`${tr('fontReady')}: ${loaded.font.metadata.fullName||file.name}`;
  if(s.positions.some(q=>q.pendingFont)||fontRef()?.file?.sha256===loaded.file.sha256){
   const trial=C.clone(s),report=DesignFile.restoreFont(trial,loaded,G);
   if(report.restored||fontRef()?.file?.sha256===loaded.file.sha256){
    if(fontRef()?.file?.sha256===loaded.file.sha256)syncUnpinnedPositions(trial);
    record('restore font');s=trial;render();
    $('fontStatus').textContent=tr('designRestored');
    if(!report.pending&&$('fontDialog').open)$('fontDialog').close();
   }else{
    $('fontStatus').textContent=tr('designMismatch');
   }
  }
 }catch{
  if(serial===fontLoadSerial)$('fontStatus').textContent=tr('fontUnreadable');
 }
 renderFontDialog();
};

$('fontAll').onclick=async()=>{
 if(!userFont?.ok)return;
 const f=userFont.file,ref={key:'local',file:{name:f.name,size:f.size,sha256:f.sha256}};
 await applyFontChoice(ref);
 $('fontDialog').close();
};

// Unobtrusive details & About/Licenses dialogs
function evidence(rows){return '<dl class="evidence">'+rows.map(([k,v])=>'<dt>'+esc(k)+'</dt><dd>'+esc(v??'—')+'</dd>').join('')+'</dl>'}
function glyphEvidence(q,x){
 if(!x?.localOutline){
  if(q.pendingFont)return evidence([['Status','Waiting for saved font file'],['File',q.pendingFont.file.name],['SHA-256',q.pendingFont.file.sha256]]);
  return '<p class="hint">'+esc(lang==='zh'?'此字位未指定字形。':'No form assigned to this position.')+'</p>';
 }
 const v=x.provenance,m=v.mapping;
 if(x.customRecord)return '<p>'+esc(tr('customForm')+' / '+x.character)+'</p>';
 if(x.sourceRecord)return '<p>'+esc(v.title)+'</p>';
 const rows=[
  ['Font',v.file.name],
  ['Scalar / Glyph ID',`${v.encodedScalar} / #${v.glyphId}`],
  ['Route',v.route],
  ['Font SHA-256',v.file.sha256],
  ['Notice',v.licenseNotice||'User-selected local font (rights not verified by SealCraft)']
 ];
 if(v.sourceNotice&&v.sourcePage)rows.push(['Source',v.sourceNotice]);
 if(m){
  rows.push(['Unicode 18 SealSources',`${m.sealHex} ↔ ${m.mcjkHex} (source-attributed UCD entry)`]);
  for(const k of ['kSEAL_THXSrc','kSEAL_CCZSrc','kSEAL_QJZSrc','kSEAL_DYCSrc','kSEAL_Rad'])if(m.sources?.[k])rows.push([k,m.sources[k]]);
 }
 return evidence(rows);
}

$('source').onclick=()=>{
 const cur=p(),x=g();
 if(x?.sourceRecord&&globalThis.showSourceDetails){globalThis.showSourceDetails(x.sourceRecord.source,x.character,x.sourceRecord.readingStatus);return}
 $('sourceTitle').textContent=tr('details');
 $('sourceBody').innerHTML=(x?formIcon(x):'')+glyphEvidence(cur,x);
 $('sourceDialog').showModal();$('sourceClose').focus();
};
$('sourceClose').onclick=()=>$('sourceDialog').close();

en.sourceCredits='Historical forms source credits';
zh.sourceCredits='歷史字形來源與授權';
if(location.protocol==='file:'){
 document.querySelector('.brand').href='./index.html';
}else{
 const item=document.createElement('li'),link=document.createElement('a');
 link.href='/source-credits';
 link.dataset.t='sourceCredits';
 link.textContent=tr('sourceCredits');
 item.append(link);
 $('aboutDialog').querySelector('.license-links').prepend(item);
}
$('aboutOpen').onclick=()=>{
 $('aboutKaiyuanVersion').textContent='v'+kaiyuanManifest.version+' · '+kaiyuanManifest.sourceCommit.slice(0,8)+' · '+(lang==='zh'?'字形審核中':'Glyph review in progress');
 $('aboutDialog').showModal();$('aboutClose').focus();
};
$('aboutClose').onclick=()=>$('aboutDialog').close();

// Export SVG dialog
$('exportOpen').onclick=()=>{
 $('exportMessage').textContent='';
 if(s.whole){
  $('exportBody').textContent=lang==='zh'?'完整來源圖像保留為單一向量圖層。':'The whole source asset is retained as one editable vector layer.';
  $('artExport').disabled=false;
  $('exportDialog').showModal();return;
 }
 const r=C.exportStatus(s,G),applied=C.appliedInscription(s,$('text').value);
 const msg=!applied?tr('designDraft'):r.allowed?tr('layerInfo'):tr({missing:'exportMissing','font-reselect':'exportPending',empty:'exportEmpty',unfit:'exportUnfit'}[r.reason]||'exportMissing');
 $('exportBody').innerHTML='<div class="export-summary"><strong>'+esc(msg)+'</strong>'+((s.wear>0||C.wearSettings(s).intensity>0)?'<p class="hint">'+esc(tr('wearExport'))+'</p>':'')+placementWarnings(C.scene(s,G)).map(w=>'<p class="warning">'+esc(w)+'</p>').join('')+'</div><ul class="layer-list">'+s.positions.map((q,i)=>{
  const x=G.find(item=>item.id===q.glyph);
  return '<li>'+esc(`#${i+1} ${q.char} — ${x?glyphSourceName(x):q.pendingFont?q.pendingFont.file.name:(lang==='zh'?'空位':'Empty')}`)+'</li>';
 }).join('')+'<li>'+esc(tr('border'))+'</li></ul>';
 if(s.positions.some(q=>G.find(g=>g.id===q.glyph)?.sourceRecord))$('exportBody').innerHTML+='<p class="hint">'+esc(lang==='zh'?'來源字形的出處及讀文依據已隨 SVG 儲存。':'Source attribution and reading evidence are included in the SVG.')+'</p>';
 $('artExport').disabled=!r.allowed||!applied;
 $('exportDialog').showModal();$('exportClose').focus();
};
$('artExport').onclick=()=>{
 if(!C.appliedInscription(s,$('text').value))return;
 try{
  const svg=C.artworkSVG(s,G,false,globalThis.SealUnicodeNotice);
  downloadFile(svg,'image/svg+xml','sealcraft-seal.svg');
  $('exportMessage').textContent=tr('exportReady');
 }catch(e){$('exportMessage').textContent=String(e.message||e)}
};
$('exportClose').onclick=()=>$('exportDialog').close();

const physicalOrderDialog=$('physicalOrderDialog');
const physicalOrderChoices=[...physicalOrderDialog.querySelectorAll('[data-physical-choice]')];
const physicalOrderMessages={artist:'physicalArtistUnavailable',stock:'physicalStockUnavailable',custom:'physicalCustomUnavailable'};
$('physicalOrderOpen').onclick=()=>{
 for(const choice of physicalOrderChoices)choice.setAttribute('aria-pressed','false');
 $('physicalOrderStatus').textContent=tr('physicalOrderPrivacy');
 physicalOrderDialog.showModal();$('physicalOrderClose').focus();
};
for(const choice of physicalOrderChoices)choice.onclick=()=>{
 for(const button of physicalOrderChoices)button.setAttribute('aria-pressed',String(button===choice));
 $('physicalOrderStatus').textContent=tr(physicalOrderMessages[choice.dataset.physicalChoice])+' '+tr('physicalOrderPrivacy');
};
$('physicalOrderClose').onclick=$('physicalOrderDone').onclick=()=>physicalOrderDialog.close();
physicalOrderDialog.addEventListener('close',()=>$('navTrigger').focus({preventScroll:true}));

function downloadFile(content,type,name){
 const url=URL.createObjectURL(new Blob([content],{type})),a=document.createElement('a');
 a.href=url;a.download=name;try{a.click()}finally{setTimeout(()=>URL.revokeObjectURL(url),1000)}
}

// Design file Save / Open (auto-restores bundled Sealie & WenKai; exact-file reselect for custom local fonts)
function designError(err){
 return tr({UNSUPPORTED_NODE_EDITS:'designNodeEdits',UNBUNDLED_HISTORICAL_SOURCE:'designUnbundled',SOURCE_TRACE_CHANGED:'designTraceChanged',LEGACY_TRACE_EDITS_UNSUPPORTED:'designTraceEdits',LEGACY_TRACE_LAYOUT_UNSUPPORTED:'designTraceLayout'}[err?.message]||'designInvalid');
}
const narrowHeader=matchMedia('(max-width:959px)');
function arrangeHeader(){
 const menu=$('navMenu'),account=$('accountOpen'),focused=document.activeElement;
 for(const popover of [menu,$('fileMenu')]){
  if(popover.matches(':popover-open'))popover.hidePopover();
 }
 $('fileTrigger').hidden=narrowHeader.matches;
 if(narrowHeader.matches){
  menu.prepend($('newSeal'),$('mySeals'),$('libraryOpen'),$('designActions'));
  $('exportOpen').after($('saveQuick'));
 }else{
  $('fileMenu').append($('newSeal'),$('designActions'));
  $('undo').before($('mySeals'),$('libraryOpen'));
  $('exportOpen').before($('saveQuick'));
 }
 if(narrowHeader.matches&&!$('saveQuick').hidden)menu.append(account);
 else $('navTrigger').before(account);
 if(focused.closest('nav')){
  const fallback=focused.closest('#fileMenu')?$('fileTrigger'):$('navTrigger');
  (focused.getClientRects().length?focused:fallback).focus();
 }
 updateDesignDirty();
}
narrowHeader.addEventListener('change',arrangeHeader);
arrangeHeader();
$('fileMenu').addEventListener('beforetoggle',event=>{
 if(event.newState==='open')$('fileMenu').style.left=$('fileTrigger').getBoundingClientRect().left+'px';
});
for(const trigger of [$('fileTrigger'),$('navTrigger')]){
 const menu=$(trigger.getAttribute('popovertarget'));
 menu.addEventListener('click',event=>{
  if(!event.target.closest('button,a')||!menu.matches(':popover-open'))return;
  menu.hidePopover();
  trigger.focus();
 },true);
}

function designIsDirty(){return JSON.stringify(s)!==designBaseline||(!s.whole&&$('text').value!==S.inscriptionText(s))}
function updateDesignDirty(){
 const dirty=designIsDirty(),mark=$('dirtyMark');
 const button=$('saveQuick').hidden?$(narrowHeader.matches?'navTrigger':'fileTrigger'):$('saveQuick');
 if(mark.parentElement!==button){
  mark.parentElement.removeAttribute('aria-description');
  button.append(mark);
 }
 mark.hidden=!dirty;
 if(dirty)button.setAttribute('aria-description',tr('unsaved'));
 else button.removeAttribute('aria-description');
}
$('text').addEventListener('input',()=>{
 markEdited();
 updateDesignDirty();
});
$('designOpen').onclick=()=>{
 $('designInput').value='';
 $('designInput').click();
};
$('designClose').onclick=()=>$('designDialog').close();
function saveDesign(status){
 $('saveConfirmation').hidden=true;
 status.hidden=false;
 if(!C.appliedInscription(s,$('text').value)){status.textContent=tr('designDraft');return false}
 try{
  const raw=DesignFile.encode(s,G);
  downloadFile(raw,'application/json','sealcraft-design.sealcraft.json');
  if(!savedSeals.current())designBaseline=JSON.stringify(s);
  updateDesignDirty();
  status.textContent=tr('designSaved');return true;
 }catch(e){status.textContent=designError(e);return false}
}
function startNewSeal(){
 loadSerial++;designSerial++;designCandidate=null;
 record('new seal');
 rememberDocument();
 if(savedSeals.current()||savedSeals.templateIds())replaceSources(bundledSources);
 savedSeals.restore(null);
 const next=s.next||1;
 s=C.create(G,'王安');s.next=Math.max(s.next,next);
 syncUnpinnedPositions(s);
 gesture=null;drag=null;pending=null;choices={};statusNote='';
 $('newSealDialog').close();
 tab='face';
 if($('tools').hidden)setFullPreview(false);
 render(true);
 $('editor').scrollTop=0;
 designBaseline=JSON.stringify(s);updateDesignDirty();
 $('text').focus();
}
$('newSeal').onclick=()=>{
 if(!designIsDirty()){startNewSeal();return}
 $('newSave').textContent=tr($('saveQuick').hidden?'downloadAndNew':'saveAndNew');
 $('newSave').disabled=!C.appliedInscription(s,$('text').value);
 $('newStatus').textContent=$('newSave').disabled?tr('designDraft'):'';
 $('newSealDialog').showModal();$('newCancel').focus();
};
$('newCancel').onclick=()=>$('newSealDialog').close();
$('newDiscard').onclick=startNewSeal;
$('newSave').onclick=()=>{
 if($('saveQuick').hidden){
  if(saveDesign($('newStatus')))startNewSeal();
 }else{
  $('newSealDialog').close();
  savedSeals.save({startNew:true});
 }
};
$('designSave').onclick=()=>saveDesign($('saveQuickStatus'));
$('saveQuick').onclick=()=>savedSeals.save();
function rememberDocument(stack=history){
 Object.assign(stack.at(-1),{baseline:designBaseline,draft:$('text').value,seal:savedSeals.current(),
  templateIds:savedSeals.templateIds(),sources:G.filter(g=>g.sourceRecord)});
}
$('designInput').onchange=async()=>{
 const serial=++designSerial,file=$('designInput').files?.[0];
 designCandidate=null;$('designApply').disabled=true;$('designPreview').textContent='';$('designStatus').textContent='';
 if(!file)return;
 $('designDialog').showModal();$('designClose').focus();
 try{
  if(file.size>DesignFile.MAX)throw Error('DESIGN_TOO_LARGE');
  const raw=await file.text();
  const trial=DesignFile.decode(raw);
  if(serial!==designSerial)return;
  designCandidate=trial;
  $('designPreview').textContent=trial.whole?trial.whole.source.title:`${S.inscriptionText(trial)} / ${tr(trial.shape)} / ${C.getPreset(trial.preset)?tr(trial.preset):tr('customLook')}`;
  $('designApply').disabled=false;
 }catch(err){
  if(serial===designSerial)$('designStatus').textContent=designError(err);
 }
};
$('designApply').onclick=async()=>{
 if(!designCandidate)return;
 const trial=designCandidate,serial=++designSerial;
 designCandidate=null;$('designApply').disabled=true;
 try{
  await prepareDesign(trial,G);
  if(serial!==designSerial||!$('designDialog').open)return;
  openDocument(trial,null);
  $('designStatus').textContent=tr('designLoaded');
  $('designDialog').close();
 }catch(err){
  if(serial===designSerial)$('designStatus').textContent=designError(err);
 }
};

async function prepareDesign(trial,registry){
  const sealieCps=DesignFile.neededSealieScalars(trial);
  if(sealieCps.length){
   await ensureSealieScalars(sealieCps);

   DesignFile.restoreSealieFromShards(trial,getSealieTuple,registry,globalThis.SealCraftSealieManifest);
   await prepareFont({key:'sealie'},trial.positions.map(q=>q.char));
  }
  const neededFonts=DesignFile.neededBundledFonts(trial);
  if(neededFonts.includes('wenkai')){
   const needFull=trial.positions.some(q=>q.pendingFont?.bundled&&q.pendingFont.file.sha256===F.BUNDLED_HASHES.wenkai&&!starterMaps.wenkai.has(q.char));
   if(needFull){
    const f=await ensureWenkai();

    DesignFile.restoreFont(trial,f,registry);
   }else{
    for(const q of trial.positions){
     const r=q.pendingFont;
     if(r?.bundled&&r.file.sha256===F.BUNDLED_HASHES.wenkai){
      const hit=C.styleGlyph(registry,q.char,'wenkai');
      if(hit&&hit.localOutline.codePoint===r.scalar&&hit.provenance.glyphId===r.glyphId){q.glyph=hit.id;q.fontStatus=null;q.fontFailure=null;delete q.pendingFont;}
     }
    }
    if(trial.positions.some(q=>q.pendingFont?.bundled&&q.pendingFont.file.sha256===F.BUNDLED_HASHES.wenkai)){
     const f=await ensureWenkai();

     DesignFile.restoreFont(trial,f,registry);
    }
   }
  }
  if(neededFonts.includes('lxgwseal')){
   const f=await ensureBundledTtf('lxgwseal');DesignFile.restoreFont(trial,f,registry);
  }
  for(const key of Object.keys(bundledCffFiles)){
   if(!neededFonts.includes(key))continue;
   try{
    const extra=trial.positions.filter(q=>q.pendingFont?.bundledKey===key).map(q=>q.pendingFont.scalar);
    const f=await ensureBundledCff(key,trial.positions.map(q=>q.char),extra);
    DesignFile.restoreFont(trial,f,registry);
   }catch{}
  }
  for(const key of ['cns','jingfeng','chongxi']){
   if(!neededFonts.includes(key))continue;
   try{const f=await ensureBundledTtf(key);DesignFile.restoreFont(trial,f,registry)}catch{}
  }
}
function restoreSources(trial,registry){
  LegacySource.restore(trial,registry);
  SourceForms.restoreDesign(trial,registry);
}
function replaceSources(sources){
 for(let i=G.length-1;i>=0;i--)if(G[i].sourceRecord)G.splice(i,1);
 SourceForms.register(sources,G);
 $('sourceCards').replaceChildren();
}
function openDocument(trial,seal,template=false){
  // Resolve embedded identities within this document before changing Studio or Undo.
  const sources=[];
  restoreSources(trial,sources);
  // A catalog revision cannot replace the snapshot embedded in a design.
  sources.unshift(...bundledSources.filter(g=>!sources.some(form=>form.id===g.id)));
  record('open design');
  rememberDocument();
  replaceSources(sources);
  savedSeals.restore(seal,template?new Set(trial.positions.map(q=>q.id)):null);
  loadSerial++;
  s=trial;gesture=null;drag=null;pending=null;choices={};statusNote='';
  $('individualInk').open=!s.whole&&C.polarity(s)==='mixed';
  designBaseline=JSON.stringify(s);
  render(true);
}

// Bilingual toggle
function setLocale(){
 document.documentElement.lang=lang==='zh'?'zh-Hant':'en';
 for(const el of document.querySelectorAll('[data-t]'))el.textContent=tr(el.dataset.t);
 $('language').textContent=lang==='zh'?'English':'繁體中文';
 for(const id of ['undo','redo','nameOpen','examplesOpen','expand','resizePanel','navTrigger']){
  $(id).title=$(id).textContent.trim();
 }
 $('customOriginal').setAttribute('aria-label',tr('customOriginal'));$('customPreview').setAttribute('aria-label',tr('customResult'));
 if(customMessage)showCustomMessage(customMessage);
 $('art').setAttribute('aria-label',tr('previewPlace'));
 for(const id of ['fontClose','aboutClose','matchClose','sourceClose','exportClose','physicalOrderClose','designClose','sealImportClose','customClose'])$(id)?.setAttribute('aria-label',tr('close'));
 render();
}
$('language').onclick=()=>{lang=lang==='en'?'zh':'en';setLocale()};

// Dialog focus cycle
for(const dlgId of ['fontDialog','aboutDialog','matchDialog','sourceDialog','exportDialog','physicalOrderDialog','designDialog','newSealDialog','sealImportDialog','customDialog','nameDialog','accountDialog','sealsDialog','sealSave','sealDetail','deleteSealDialog']){
 const dialog=$(dlgId);
 dialog.addEventListener('keydown',e=>{
  if(!dialog.open||e.key!=='Tab'||e.ctrlKey||e.metaKey||e.defaultPrevented)return;
  const items=[...dialog.querySelectorAll('button,input,select,a[href],summary,[tabindex]')].filter(el=>!el.disabled&&el.tabIndex>=0&&!el.closest('[hidden]')&&el.getClientRects().length);
  if(!items.length)return;
  const i=items.indexOf(document.activeElement),target=e.shiftKey?(i<=0?items.at(-1):null):(i<0||i===items.length-1?items[0]:null);
  if(target){e.preventDefault();target.focus({preventScroll:dialog.scrollHeight<=dialog.clientHeight})}
 });
}

// Initial paint uses starter outlines before loading full fonts.
syncUnpinnedPositions(s);
designBaseline=JSON.stringify(s);
setLocale();
