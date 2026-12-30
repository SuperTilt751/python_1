"use strict";
(() => {
  const model=data.oms, restricted=!!data.entries, labels=model.statuses;
  const day=el("omsDay"), region=el("omsRegion"), manager=el("omsOwner"), issue=el("omsIssue");
  const monitored=new Set(Object.values(model.coverage).flat());
  const ages=["≤30 days","31–60 days","61–90 days",">90 days"];
  const fmt=n=>n.toLocaleString("en-US");
  const styles=["green","amber","red","gray"];
  const tests=model.groups.map(group=>x=>group.includes(x.s));
  const node=(tag,txt,cls)=>{
    const x=document.createElement(tag);
    if(txt!=null)x.textContent=txt;
    if(cls)x.className=cls;
    return x;
  };
  const action=(title,fn,cls)=>{
    const b=node("button",title,cls);b.onclick=fn;return b;
  };
  function choices(select, options){
    select.replaceChildren(...options.map(([v,t])=>new Option(t,v)));
  }
  function setManagers(){
    choices(manager,[["","All managers"],...owners.map(([r,m],i)=>[i,m+" · "+r])
      .filter(([i])=>!region.value||owners[i][0]===region.value)]);
  }
  function resetOMS(){
    choices(day,days.slice().reverse().map(([d])=>[d,formatDate(d)]));
    choices(region,[["","All regions"],...Array.from(new Set(owners.map(x=>x[0])),x=>[x,x])]);
    choices(issue,[["","All monitored OMS"],...omsIds.filter(i=>monitored.has(i)).map(i=>[i,reportLabel(i)])]);
    setManagers();
  }
  function chooseOMS(show){
    el("inventoryView").hidden=show;el("omsView").hidden=!show;
    el("inventoryTab").setAttribute("aria-pressed",!show);
    el("omsTab").setAttribute("aria-pressed",show);
    if(show) draw(); else render();
  }
  el("inventoryTab").onclick=()=>chooseOMS(false);
  el("omsTab").onclick=()=>chooseOMS(true);
  el("omsReset").onclick=()=>{resetOMS();draw()};
  region.onchange=()=>{setManagers();draw()};
  day.onchange=manager.onchange=issue.onchange=draw;
  el("omsRule").textContent="Managed covers items before the fifth business day after Start Date or Last Comment Date. Each comment restarts the "+model.window+"-business-day window. Counting starts on the next business day. When Start Date is absent, the importer uses the opening date derived from the reported age.";
  el("calendarInfo").textContent="Monday through Friday. "+(model.holidays.length ?
    "Additional closures: "+model.holidays.join(", "):"No additional holidays excluded. Dates use the source calendar day. Slash-form dates are read month first.");
  resetOMS();
  function inScope(i,o){
    return (!issue.value||+issue.value===i)&&(!region.value||owners[o][0]===region.value)&&
      (!manager.value||+manager.value===o);
  }
  function coverage([stamp,buckets]){
    return (model.coverage[stamp]||[]).filter(i=>
      buckets[i].some(([group])=>group.some(o=>inScope(i,o))));
  }
  function stats(rows){
    const totals=labels.map(()=>0);
    for(const row of rows){
      model.groups.forEach((group,i)=>{
        if(group.includes(row[4]))totals[i]+=row[5];
      });
    }
    return totals;
  }
  function measureGrid(parent,first){
    const body=grid(parent,[first,...labels]);
    body.closest("table").classList.add("omsMeasures");
    return body;
  }
  function historyTable(body,byDate,observations){
    const scope=observations.map(coverage);
    const varies=scope.some(codes=>codes.join()!==scope[0].join());
    const info="Select a date to review its snapshot."+(varies?" An asterisk marks a different set of monitored codes.":"");
    const history=card(body,"Snapshot history",info);
    const hist=measureGrid(history,"Reporting date");
    observations.forEach(([d],pos)=>{
      const codes=scope[pos], changed=codes.join()!==scope[0].join();
      const tr=hist.insertRow(), th=node("th");
      const button=action(formatDate(d)+(changed?" *":""),()=>{
        day.value=d;draw();el("omsView").scrollIntoView();
      },"omsLink");
      button.title=codes.length?codes.map(i=>reports[i]).join(", "):"No coverage";
      th.append(button);tr.append(th);
      const values=stats(byDate.get(d)||[]);
      values.forEach((n,i)=>{
        const td=tr.insertCell();
        td.textContent=codes.length ? fmt(n) : "N/A";
        if(i===2&&n)td.className="priority";
      });
    });
  }
  function card(parent,title,desc){
    const panel=node("section",null,"card omsCard");panel.append(node("h2",title));
    if(desc)panel.append(node("div",desc,"muted"));
    parent.append(panel);return panel;
  }
  function grid(parent,head){
    const scroll=node("div",null,"scroll"), table=node("table"), tr=table.createTHead().insertRow();
    head.forEach(h=>tr.append(node("th",h)));
    scroll.append(table);parent.append(scroll);
    return table.createTBody();
  }
  const get=(r,...names)=>((r[13]||[]).find(c=>names.includes(String(c[1]).toLowerCase().replace(/[^a-z0-9]/g,"")))||[])[2]||"";
  function record(r){
    const [s,deadline,over,why]=r[14];
    return {r,s,deadline,over,why,a:[30,60,90].filter(v=>r[2]>v).length,
      analyst:r[5]||"Unassigned",client:get(r,"client","borrower","singlename"),
      comment:get(r,"lastcomment"),stamp:get(r,"lastcommentdate")};
  }
  function draw(){
    const body=el("omsBody");body.replaceChildren();
    const date=day.value;
    const byDate=new Map();
    for(const row of model.counts){
      if(!inScope(row[1],row[2])||row[0]>date)continue;
      if(!byDate.has(row[0]))byDate.set(row[0],[]);
      byDate.get(row[0]).push(row);
    }
    const observations=days.filter(([d])=>d<=date).slice(-12).reverse();
    const covered=coverage(observations[0]);
    el("omsCoverage").textContent="Monitored issues for this selection · "+(covered.map(i=>reports[i]).join(", ")||"None")+". N/A indicates a snapshot without monitoring for this selection.";
    if(!covered.length){
      body.append(node("p","N/A · No OMS comment monitoring for this issue and ownership selection on "+formatDate(date)+".","omsNotice"));
      historyTable(body,byDate,observations);
      return;
    }
    const active=byDate.get(date)||[], numbers=stats(active);
    const records=restricted?(data.entries[date]||[]).filter(r=>r[14]&&inScope(r[0],r[1])).map(record):[];
    const queue=node("section",null,"card omsCard");
    function inspect(name,filter){
      showQueue(queue,records.filter(filter),name,date);
      queue.scrollIntoView({block:"start"});
    }
    function cell(tr,count,name,fn,style){
      const td=tr.insertCell();if(count&&style)td.className=style;
      if(restricted&&count&&fn){
        const b=action(fmt(count),fn,"omsLink");b.title=name;b.setAttribute("aria-label",name+" "+count);td.append(b);
      }else td.textContent=fmt(count);
    }
    function measures(tr,name,values,include){
      tr.append(node("th",name));
      labels.forEach((label,i)=>{
        const desc=name+" · "+label;
        cell(tr,values[i],desc,()=>inspect(desc,x=>include(x)&&tests[i](x)),i===2?"priority":"");
      });
    }
    const cards=node("div",null,"omsCards");
    labels.forEach((name,i)=>{
      const box=restricted&&numbers[i]?action(null,()=>inspect(name,tests[i])):node("div");
      box.className="omsStat "+styles[i];
      box.append(node("span",name),node("strong",fmt(numbers[i])));
      cards.append(box);
    });
    body.append(cards);
    if(!active.length)body.append(node("p","No open items for the monitored issues in this selection.","omsNotice"));
    const heat=card(body,"Follow-up by item age","Overdue includes items due today. The over-30 column shows the subset open longer than 30 calendar days.");
    const mat=measureGrid(heat,"Item age");
    ages.forEach((name,a)=>{
      measures(mat.insertRow(),name,stats(active.filter(row=>row[3]===a)),x=>x.a===a);
    });
    const total=mat.insertRow();
    total.className="omsTotal";
    measures(total,"Total",numbers,()=>true);
    const team=card(body,"Ownership");
    const ownersGrid=node("div");
    function ownerRows(analyst){
      ownersGrid.replaceChildren();
      const groups=new Map();
      function add(key,label,row){
        if(!groups.has(key))groups.set(key,{label,rows:[]});
        groups.get(key).rows.push(row);
      }
      const person=x=>JSON.stringify([x.r[1],x.r[6],x.analyst]);
      if(analyst)for(const x of records)add(person(x),[x.analyst,x.r[6],owners[x.r[1]][1]].join(" · "),[date,0,0,x.a,x.s,1]);
      else for(const row of active)add(row[2],owners[row[2]][1]+" · "+owners[row[2]][0],row);
      const table=measureGrid(ownersGrid,analyst?"Analyst · Team · Manager":"Manager · Region");
      const sorted=[...groups].map(([key,g])=>[key,g.label,stats(g.rows)])
        .sort((a,b)=>b[2][2]-a[2][2]||b[2][1]-a[2][1]||a[1].localeCompare(b[1]));
      for(const [key,name,values] of sorted){
        measures(table.insertRow(),name,values,x=>(analyst?person(x):x.r[1])===key);
      }
    }
    if(restricted){
      const mode=node("select");mode.setAttribute("aria-label","Ownership grouping");
      choices(mode,[["manager","By manager"],["analyst","By analyst"]]);
      mode.onchange=()=>ownerRows(mode.value==="analyst");
      const title=node("div",null,"line omsTitle");
      title.append(team.firstChild,mode);team.append(title);
    }
    team.append(ownersGrid);ownerRows(false);
    historyTable(body,byDate,observations);
    if(restricted){
      body.append(queue);
      showQueue(queue,records,"All items · priority order",date);
    }
  }
  function showQueue(panel,items,name,date){
    panel.replaceChildren();
    const top=node("div",null,"line");top.append(node("h2","Entry review"));
    const all=action("Show all",()=>showQueue(panel, (data.entries[date]||[]).filter(r=>r[14]&&inScope(r[0],r[1])).map(record),"All items · priority order",date));top.append(all);panel.append(top,node("p",name,"muted"));
    const rank=x=>[3,1,0,2][x.s];
    items.sort((a,b)=>rank(a)-rank(b)||b.over-a.over||b.r[2]-a.r[2]);
    const search=node("input");search.type="search";search.placeholder="Search client, analyst or comment";
    search.setAttribute("aria-label","Search OMS entries");
    const table=node("div"), foot=node("div",null,"line");
    panel.append(search,table,foot);
    let page=0;
    function update(){
      table.replaceChildren();foot.replaceChildren();
      const term=search.value.toLowerCase().trim();
      const list=term?items.filter(x=>[x.client,x.analyst,x.comment,reportLabel(x.r[0]),labels[x.s],...(x.r[13]||[]).flat()].join(" ").toLowerCase().includes(term)):items;
      const tbody=grid(table,["Client / issue","Status","Due","Days past due¹","Age","Analyst","Last comment date","Last comment","Source"]);
      tbody.className="omsQueue";
      for(const x of list.slice(page*25,page*25+25)){
        const tr=tbody.insertRow(),r=x.r;
        const th=node("th"),raw=node("details"),summary=node("summary", (x.client||"View source")+" · "+reports[r[0]]);
        raw.append(summary);
        for(const [letter,h,v] of r[13]||[])raw.append(node("div",(h||"Field")+" ["+letter+"] · "+(v??"—")));
        if(!r[13])raw.append(node("div","Original fields unavailable for this snapshot."));
        th.append(raw);tr.append(th);
        const status=tr.insertCell();status.className=styles[x.s];
        status.textContent=labels[x.s]+(x.why?" · "+x.why:"");
        for(const val of [x.deadline,x.over,r[2],x.analyst,x.stamp,x.comment,[r[9],r[10],r[11]].filter(Boolean).join(" · ")]){
          tr.insertCell().textContent=val==null||val===""?"—":val;
        }
        if(x.a)tr.cells[4].className="blue";
      }
      const prev=action("Previous",()=>{page--;update()}),next=action("Next",()=>{page++;update()});
      prev.disabled=!page;next.disabled=(page+1)*25>=list.length;
      foot.append(node("span",fmt(list.length)+" entries · "+date+" · ¹ Business days after deadline, including zero for items due today","muted"),prev,node("span",(page+1)+" / "+Math.max(1,Math.ceil(list.length/25))),next);
    }
    search.oninput=()=>{page=0;update()};update();
  }
})();
