// Synthetic geometries for exercising source-form import and design persistence.
const sha='a'.repeat(64);
module.exports={format:'SealCraft-source-forms',version:1,forms:['王','安'].map((character,i)=>({
 id:'test-'+i,character,readingStatus:'source_label',path:'M0 0 L10 0 L10 12 L0 12 Z M2 2 L2 8 L8 8 L8 2 Z',fillRule:'evenodd',
 source:{title:'Fixture',creator:'Fixture',holder:'Fixture',provider:'Fixture',dataset:'Fixture',url:'https://example.invalid/',record:'test-'+i,sourceId:'test',cropSha256:sha,svgSha256:sha,license:'Fixture',notice:'Synthetic fixture'}
}))};
