import SwiftUI

enum ResultPhase {
    case loading
    case loaded(Product, PersonalResult, Bool)   // product, personal, fromCache
    case unknown(String, Bool)                   // ean, offline
    case failed
}

struct ScoreRing: View {
    let value: Int?
    let band: String
    @ScaledMetric(relativeTo: .largeTitle) private var size: CGFloat = 96
    var body: some View {
        ZStack {
            Circle().stroke(Theme.greyBg, lineWidth: 10)
            if let v = value {
                Circle().trim(from: 0, to: CGFloat(min(max(v, 0), 100)) / 100)
                    .stroke(Theme.ringColor(band), style: StrokeStyle(lineWidth: 10, lineCap: .round))
                    .rotationEffect(.degrees(-90))
            }
            VStack(spacing: 0) {
                Text(value.map { String($0) } ?? "–").font(.system(.largeTitle, design: .rounded).weight(.heavy)).foregroundColor(Theme.ink)
                Text("/100").font(.caption2).foregroundColor(Theme.muted)
            }
        }
        .frame(width: size, height: size)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(value.map { "\($0) / 100" } ?? tr("band.nodata"))
    }
}

struct SealView: View {
    let code: String
    private var lines: [String] {
        switch code {
        case "azucares": return ["EXCESO EN", "AZÚCARES"]
        case "sodio": return ["EXCESO EN", "SODIO"]
        case "grasas_sat": return ["EXCESO EN", "GRASAS", "SATURADAS"]
        case "grasas_trans": return ["EXCESO EN", "GRASAS", "TRANS"]
        case "edulcorantes": return ["CONTIENE", "EDULCORANTES"]
        default: return [code.uppercased()]
        }
    }
    var body: some View {
        VStack(spacing: 6) {
            ZStack {
                Octagon().fill(Color.black).frame(width: 84, height: 84)
                Octagon().stroke(Color.white, lineWidth: 2).frame(width: 74, height: 74)
                VStack(spacing: 0) {
                    ForEach(lines, id: \.self) { l in
                        Text(l).font(.system(size: 11, weight: .heavy)).foregroundColor(.white).minimumScaleFactor(0.6).lineLimit(1)
                    }
                }
                .frame(width: 70)
            }
            Text(tr("seal." + code)).font(.caption).foregroundColor(Theme.muted).multilineTextAlignment(.center).frame(width: 96)
        }
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(tr("seal." + code))
    }
}

struct Octagon: Shape {
    func path(in r: CGRect) -> Path {
        let c = min(r.width, r.height) * 0.3
        var p = Path()
        p.move(to: CGPoint(x: r.minX + c, y: r.minY))
        p.addLine(to: CGPoint(x: r.maxX - c, y: r.minY))
        p.addLine(to: CGPoint(x: r.maxX, y: r.minY + c))
        p.addLine(to: CGPoint(x: r.maxX, y: r.maxY - c))
        p.addLine(to: CGPoint(x: r.maxX - c, y: r.maxY))
        p.addLine(to: CGPoint(x: r.minX + c, y: r.maxY))
        p.addLine(to: CGPoint(x: r.minX, y: r.maxY - c))
        p.addLine(to: CGPoint(x: r.minX, y: r.minY + c))
        p.closeSubpath()
        return p
    }
}

struct ResultView: View {
    let ean: String
    let fromScan: Bool
    @EnvironmentObject var store: AppStore
    @State private var phase: ResultPhase = .loading
    @State private var showMethod = false
    @State private var showReport = false
    @State private var showStores = false
    @State private var showAdd = false
    @State private var showConfidence = false
    @State private var addAfterConfidence = false
    @State private var showWhy = false
    @State private var showCompat = false
    @State private var showLists = false
    @State private var recorded = false

    var body: some View {
        ScrollView {
            VStack(spacing: 14) {
                switch phase {
                case .loading:
                    VStack(spacing: 12) {
                        ProgressView().padding(.top, 40)
                        Text(tr("result.loading")).foregroundColor(Theme.muted)
                    }
                case .loaded(let p, let per, let cached):
                    content(p, per, cached)
                case .unknown(let e, let offline):
                    UnknownView(ean: e, offline: offline, onReload: { Task { await load() } })
                case .failed:
                    VStack(spacing: 12) {
                        Image(systemName: "exclamationmark.triangle").font(.largeTitle).foregroundColor(Theme.warn)
                        Text(tr("err.title")).font(.headline)
                        Text(tr("err.body")).foregroundColor(Theme.muted).multilineTextAlignment(.center)
                        Button(tr("common.retry")) { Task { await load() } }.buttonStyle(PrimaryButtonStyle())
                    }.padding(.top, 40)
                }
            }
            .padding(16)
        }
        .background(Theme.bg.ignoresSafeArea())
        .navigationTitle(tr("result.title"))
        .navigationBarTitleDisplayMode(.inline)
        .task { await load() }
        .sheet(isPresented: $showMethod) { if case .loaded(let p, _, _) = phase { MethodView(p: p) } }
        .sheet(isPresented: $showCompat) { if case .loaded(let p, let per, _) = phase { CompatView(p: p, per: per).environmentObject(store) } }
        .sheet(isPresented: $showLists) { if case .loaded(let p, _, _) = phase { ListPickerView(p: p).environmentObject(store) } }
        .sheet(isPresented: $showReport) { ReportView(ean: ean) }
        .sheet(isPresented: $showStores) { if case .loaded(let p, _, _) = phase { StoresView(p: p) } }
        .sheet(isPresented: $showConfidence, onDismiss: { if addAfterConfidence { addAfterConfidence = false; showAdd = true } }) {
            if case .loaded(let p, _, _) = phase { ConfidenceView(p: p, onContribute: { addAfterConfidence = true; showConfidence = false }) }
        }
        .sheet(isPresented: $showWhy) { if case .loaded(let p, _, _) = phase { WhyView(items: p.why?.items ?? []) } }
        .sheet(isPresented: $showAdd) {
            // Photos of the table / ingredients for a product we hold with missing data: read on-device, scored by the server at once, then reload.
            ScrollView { UnknownView(ean: ean, offline: false, onReload: { showAdd = false; Task { await load() } }).padding(16) }
        }
    }

    private func load() async {
        phase = .loading
        let r = await API.fetchProduct(ean)
        switch r {
        case .ok(let p):
            var server: PersonalResult? = nil
            if p.kind != "pet" && store.profile.filterCount(consent: store.consent) > 0 {
                server = await API.fetchFit(p.ean, profile: store.profile, consent: store.consent)
            }
            finish(p, Matcher.personal(server: server, p, profile: store.profile, consent: store.consent), false)
        case .cached(let p):
            finish(p, Matcher.personal(server: nil, p, profile: store.profile, consent: store.consent), true)
        case .unknown(let e): phase = .unknown(e, false)
        case .offline: phase = .unknown(ean, true)
        case .failed: phase = .failed
        }
    }

    private func finish(_ p: Product, _ per: PersonalResult, _ cached: Bool) {
        phase = .loaded(p, per, cached)
        if !recorded { recorded = true; store.record(p) }
    }

    // MARK: content

    @ViewBuilder
    private func content(_ p: Product, _ per: PersonalResult, _ cached: Bool) -> some View {
        let gBand = p.score?.band ?? "nodata"
        let band = per.hardFail ? "noapto" : gBand
        header(p)
        if cached { note("wifi.slash", tr("result.offline"), Theme.infoBg) }
        ForEach(p.alerts.filter { !$0.learnMoreOnly && $0.severity == "recall" }, id: \.title) { a in invima(a) }
        verdict(p, per, band, gBand)
        if p.kind != "pet" { alertsCard(p, per) }
        if p.isFood { sealsCard(p) }          // Res. 810/2492 only applies to food
        whyCard(p)
        if p.isFood { goodBadCard(p) }
        if let pr = p.price { priceCard(p, pr) } else { Card { CardTitle("tag.fill", tr("price.title")); Text(tr("price.none")).foregroundColor(Theme.muted) } }
        NearbyCard(ean: p.ean, price: p.price, restricted: store.profile.filterCount(consent: store.consent) > 0)
        whereCard(p)
        // The server does not know a guest's profile, so (as on the web) no swaps are offered when the product clashes with it.
        if store.config.showAlternatives && p.score != nil && ["malo", "regular"].contains(gBand) && per.rows.isEmpty && !per.hardFail {
            AlternativesCard(ean: p.ean)
        }
        ForEach(p.alerts.filter { !$0.learnMoreOnly && $0.severity != "recall" }, id: \.title) { a in invima(a) }
        moreCard(p, per)
        Text((L10n.shared.current.hasPrefix("es") ? p.disclaimer : nil) ?? tr("disc.short")).font(.footnote).foregroundColor(Theme.muted)
        Text(tr("disc.neutral")).font(.footnote).foregroundColor(Theme.muted)
        if p.attributionOFF { Text(tr("disc.off")).font(.footnote).foregroundColor(Theme.muted) }
    }

    private func note(_ icon: String, _ text: String, _ bg: Color) -> some View {
        HStack(alignment: .top, spacing: 8) {
            Image(systemName: icon)
            Text(text).font(.subheadline).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
        }
        .padding(12).background(bg).clipShape(RoundedRectangle(cornerRadius: 12)).foregroundColor(Theme.ink)
    }

    private func header(_ p: Product) -> some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(alignment: .top, spacing: 12) {
                Thumb(raw: p.images, size: 84)
                VStack(alignment: .leading, spacing: 4) {
                    Text(p.name).font(.title3.weight(.bold)).foregroundColor(Theme.ink).fixedSize(horizontal: false, vertical: true)
                    Text([p.brand, p.quantity].filter { !$0.isEmpty }.joined(separator: " · ")).font(.subheadline).foregroundColor(Theme.muted)
                    let srcKey = p.isEstimated ? "src.est" : (p.dataSource == nil ? (p.hasNutrition ? "src.store" : "src.none") : (p.dataSource!.lowercased().contains("off") ? "src.store" : "src.label"))
                    if p.isFood {
                        Text(tr(srcKey)).font(.caption).padding(.horizontal, 8).padding(.vertical, 3).background(Theme.surface2).clipShape(Capsule()).foregroundColor(Theme.muted)
                    }
                }
                Spacer(minLength: 0)
            }
            FlowLayout(spacing: 8) {
                Button { store.toggleFav(p) } label: {
                    Label(store.isFav(p.ean) ? tr("act.saved") : tr("act.save"), systemImage: store.isFav(p.ean) ? "heart.fill" : "heart")
                }.buttonStyle(QuietButtonStyle()).accessibilityIdentifier("act.save")
                Button { showLists = true } label: { Label(tr("act.list"), systemImage: "list.bullet") }
                    .buttonStyle(QuietButtonStyle()).accessibilityIdentifier("act.list")
                ShareLink(item: p.score.map { tr("share.text", ["name": p.name, "n": String($0.value), "band": bandWord($0.band)]) } ?? p.name) {
                    Label(tr("act.share"), systemImage: "square.and.arrow.up")
                }.buttonStyle(QuietButtonStyle())
                Button { showReport = true } label: { Label(tr("act.report"), systemImage: "flag") }
                    .buttonStyle(QuietButtonStyle()).accessibilityIdentifier("act.report")
            }
        }
    }

    private func verdictWord(_ p: Product, _ per: PersonalResult, _ gBand: String) -> String {
        if per.hardFail { return tr("band.noapto") }
        if p.score != nil { return bandWord(gBand) }
        switch p.scoreState {
        case "info": return tr("verdict.info")
        case "not_applicable": return tr("verdict.na")
        default: return tr("band.nodata")
        }
    }

    private func verdict(_ p: Product, _ per: PersonalResult, _ band: String, _ gBand: String) -> some View {
        let state = p.scoreState
        let c = p.confidence
        return Card {
            HStack(alignment: .center, spacing: 16) {
                ScoreRing(value: p.score?.value, band: gBand)
                VStack(alignment: .leading, spacing: 6) {
                    HStack(spacing: 6) {
                        Image(systemName: Theme.bandIcon(band))
                        Text(verdictWord(p, per, gBand))
                            .font(.title3.weight(.heavy))
                            .fixedSize(horizontal: false, vertical: true)
                            .accessibilityIdentifier("verdict.word")
                    }
                    .foregroundColor(Theme.ringColor(band))
                    if per.hardFail, let s = p.score { Text(tr("verdict.general", ["band": bandWord(gBand), "n": String(s.value)])).font(.footnote).foregroundColor(Theme.muted) }
                    if state == "scored" || state == "unrated" { ConfidenceBadge(c: c) { showConfidence = true } }
                    if p.score == nil, L10n.shared.current == "es-CO", let sum = p.why?.summary {
                        Text(sum).font(.footnote).foregroundColor(Theme.muted).fixedSize(horizontal: false, vertical: true)
                    }
                    if p.whoCapApplied { Text(tr("verdict.cap")).font(.footnote).foregroundColor(Theme.muted) }
                }
                Spacer(minLength: 0)
            }
            if state == "unrated" {
                note("camera", tr("nodata.ask"), Theme.infoBg)
                Button { showAdd = true } label: { Label(tr("contrib.cta"), systemImage: "camera.fill") }
                    .buttonStyle(PrimaryButtonStyle()).accessibilityIdentifier("nodata.add")
            }
            if p.score != nil {
                Button { showMethod = true } label: { Label(tr("verdict.breakdown"), systemImage: "info.circle") }
                    .font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText).accessibilityIdentifier("method.open")
            }
        }
    }

    private func bandWord(_ b: String) -> String { tr("band." + b) }

    @ViewBuilder
    private func whyCard(_ p: Product) -> some View {
        if let items = p.why?.items, !items.isEmpty {
            Card {
                CardTitle("info.circle.fill", tr(p.score != nil ? "why.title" : "why.title_info"))
                WhyList(items: Array(items.prefix(3)))
                if items.count > 3 {
                    Button { showWhy = true } label: { Label(tr("why.all", ["n": String(items.count)]), systemImage: "chevron.right") }
                        .font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText).accessibilityIdentifier("why.all")
                }
            }
        }
    }

    private func alertsCard(_ p: Product, _ per: PersonalResult) -> some View {
        Card {
            CardTitle("exclamationmark.triangle.fill", tr("alerts.title"))
            if per.selected == 0 {
                Text(tr("alerts.empty")).foregroundColor(Theme.muted).font(.subheadline)
                Button { store.sheet = nil; store.tab = .profile; store.showOnboarding = true } label: { Label(tr("alerts.cta"), systemImage: "person.crop.circle") }
                    .buttonStyle(PrimaryButtonStyle())
            } else {
                ForEach(Array(per.rows.enumerated()), id: \.offset) { _, r in flagRow(r) }
                if !per.unknown.isEmpty {
                    flagBox("questionmark.circle.fill", tr("alerts.unknown", n: per.unknown.count), p.hasIngredients ? tr("alerts.unknown_why") : tr("alerts.unknown_noing"), Theme.greyBg, Theme.muted)
                }
                if per.rows.isEmpty && per.unknown.isEmpty {
                    flagBox("checkmark.circle.fill", tr("alerts.fits"), tr("alerts.check_pack"), Theme.okBg, Theme.ok)
                }
                let missed = Matcher.notFound(p, profile: store.profile)
                if !missed.isEmpty {
                    Text(tr("alerts.notfound", ["x": missed.map { Options.shared.flagLabel($0).lowercased() }.joined(separator: ", ")]))
                        .font(.footnote).foregroundColor(Theme.muted).fixedSize(horizontal: false, vertical: true)
                }
                if per.rows.contains(where: { $0.layer == "condition" }) { Text(tr("alerts.doctor")).font(.footnote).foregroundColor(Theme.muted) }
            }
        }
    }

    private func flagRow(_ r: PersonalRow) -> some View {
        let danger = r.level == "danger"
        let lab = Options.shared.flagLabel(r.key)
        var head = r.headline
        if head.isEmpty || L10n.shared.current != "es-CO" {
            switch r.layer {
            case "custom": head = tr("alerts.custom", ["x": r.reasons.first ?? ""])
            case "allergy": head = r.status == "contains" ? tr("alerts.al.contains", ["x": lab]) : tr("alerts.al.traces", ["x": lab])
            case "intolerance": head = tr("alerts.in." + (["contains", "reduced"].contains(r.status) ? r.status : "traces"), ["x": lab])
            case "diet": head = r.status == "no" ? tr("alerts.d.no", ["x": lab]) : tr("alerts.d.caution", ["x": lab])
            default: head = r.status == "avoid" ? tr("alerts.c.avoid", ["x": lab]) : tr("alerts.c.caution", ["x": lab])
            }
        }
        let det = r.reasons.isEmpty ? nil : tr("alerts.found", ["x": r.reasons.prefix(3).joined(separator: ", ")])
        return flagBox(danger ? "octagon.fill" : "exclamationmark.triangle.fill", head, det,
                       danger ? Theme.dangerBg : (r.level == "check" ? Theme.infoBg : Theme.warnBg), danger ? Theme.danger : (r.level == "check" ? Theme.ink : Theme.warn))
    }

    private func flagBox(_ icon: String, _ title: String, _ detail: String?, _ bg: Color, _ fg: Color) -> some View {
        HStack(alignment: .top, spacing: 10) {
            Image(systemName: icon).foregroundColor(fg)
            VStack(alignment: .leading, spacing: 2) {
                Text(title).font(.subheadline.weight(.bold)).foregroundColor(fg).fixedSize(horizontal: false, vertical: true)
                if let d = detail { Text(d).font(.footnote).foregroundColor(Theme.ink).fixedSize(horizontal: false, vertical: true) }
            }
            Spacer(minLength: 0)
        }
        .padding(12).background(bg).clipShape(RoundedRectangle(cornerRadius: 12))
    }

    private func sealsCard(_ p: Product) -> some View {
        Card {
            CardTitle("octagon.fill", tr("seals.title"))
            if !p.sealsComputed.isEmpty {
                FlowLayout(spacing: 12) { ForEach(p.sealsComputed, id: \.self) { SealView(code: $0) } }
                Text(tr("seals.computed")).font(.footnote).foregroundColor(Theme.muted).fixedSize(horizontal: false, vertical: true)
                if let u = URL(string: sealRuleURL) { Link(tr("why.see_rule"), destination: u).font(.footnote.weight(.semibold)).foregroundColor(Theme.accentText) }
            } else if p.hasNutrition {
                Text(tr("seals.none"))
                if p.noSealsNote { note("info.circle", tr("seals.nosafe"), Theme.infoBg) }
            } else {
                Text(tr("seals.nodata")).foregroundColor(Theme.muted)
            }
            if p.sealsMismatch { note("exclamationmark.triangle", tr("seals.mismatch"), Theme.warnBg) }
        }
    }

    private func goodBadCard(_ p: Product) -> some View {
        var (good, bad) = Levels.goodBad(p, lang: L10n.shared.current)
        for a in p.additives.filter({ $0.cls == "A2" || $0.cls == "A3" }).sorted(by: { $0.cls > $1.cls }).prefix(2) {
            bad.insert(GoodBadItem(text: tr("gb.bad.additive", ["x": a.name]), value: ""), at: 0)
        }
        if p.hasIngredients && !p.additives.contains(where: { $0.cls == "A2" || $0.cls == "A3" }) && !p.additives.contains(where: { $0.cls == "A1" }) {
            good.append(GoodBadItem(text: tr("gb.good.no_additives"), value: ""))
        }
        return Card {
            CardTitle("checkmark.seal.fill", tr("gb.title"))
            if good.isEmpty && bad.isEmpty {
                Text(tr("gb.none")).foregroundColor(Theme.muted)
            } else {
                if !good.isEmpty { gbColumn(tr("gb.good"), good, "checkmark.circle.fill", Theme.ok) }
                if !bad.isEmpty { gbColumn(tr("gb.bad"), Array(bad.prefix(3)), "exclamationmark.triangle.fill", Theme.danger) }
            }
        }
    }

    private func gbColumn(_ title: String, _ items: [GoodBadItem], _ icon: String, _ color: Color) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.subheadline.weight(.bold)).foregroundColor(color)
            ForEach(items) { it in
                HStack(alignment: .firstTextBaseline, spacing: 8) {
                    Image(systemName: icon).foregroundColor(color).font(.subheadline)
                    (Text(it.text).bold() + Text(it.value.isEmpty ? "" : " · " + it.value).foregroundColor(Theme.muted))
                        .font(.subheadline).fixedSize(horizontal: false, vertical: true)
                }
            }
        }
    }

    private func priceCard(_ p: Product, _ pr: PriceInfo) -> some View {
        Card {
            CardTitle("tag.fill", tr("price.title"))
            if pr.outdated {
                Text(tr("price.stale_only")).foregroundColor(Theme.muted)
            } else if let c = pr.cheapest {
                let name = prettyStore(c.store)
                HStack(alignment: .firstTextBaseline, spacing: 6) {
                    Text(Fmt.cop(c.price)).font(.title2.weight(.heavy)).foregroundColor(Theme.ink)
                    Text(pr.claimCheapest ? tr("price.from", ["s": name]) : tr("price.last", ["s": name])).font(.subheadline)
                }
                Text(tr("price.seen", ["d": daysText(c.days)])).font(.footnote).foregroundColor(Theme.muted)
                if let u = c.perUnit { Text(tr("price.pum", ["p": Fmt.cop(u), "u": c.unitLabel ?? "kg"])).font(.footnote).foregroundColor(Theme.muted) }
                if pr.nStores > 1 && pr.max > pr.min {
                    PriceRange(pr: pr)
                    Text(tr("price.avg", ["c": Fmt.cop(pr.avg), "n": String(pr.nStores)])).font(.footnote).foregroundColor(Theme.muted)
                    if pr.claimCheapest && pr.savings >= 100 { Text(tr("price.save", ["s": Fmt.cop(pr.savings)])).font(.subheadline.weight(.bold)).foregroundColor(Theme.ok) }
                } else {
                    Text(tr("price.one_store", n: pr.nStores)).font(.footnote).foregroundColor(Theme.muted)
                }
            }
            Button { showStores = true } label: { Label(tr("price.all"), systemImage: "storefront") }
                .font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText).accessibilityIdentifier("price.all")
        }
    }

    private func daysText(_ d: Int?) -> String {
        guard let d = d else { return "" }
        return d == 0 ? tr("price.today") : tr("price.ago", n: d)
    }

    @ViewBuilder
    private func whereCard(_ p: Product) -> some View {
        let names = storeNames(p)
        if !names.isEmpty {
            Card {
                CardTitle("storefront.fill", tr("where.title"))
                FlowLayout(spacing: 8) { ForEach(names, id: \.self) { Chip(text: $0, on: false) } }
            }
        }
    }

    private func storeNames(_ p: Product) -> [String] {
        let raw = !p.stores.isEmpty ? p.stores : (p.price?.stores.map { $0.store } ?? [])
        var seen = Set<String>()
        var out: [String] = []
        for r in raw { let n = prettyStore(r); if seen.insert(n).inserted { out.append(n) } }
        return out
    }

    private func invima(_ a: InvimaAlert) -> some View {
        let key = a.severity == "recall" ? "retiro" : (a.severity == "fraud" ? "fraude" : "incumple")
        return VStack(alignment: .leading, spacing: 4) {
            HStack { Image(systemName: "exclamationmark.octagon.fill"); Text(tr("inv." + key + ".h")).font(.subheadline.weight(.bold)) }
            Text(tr("inv." + key + ".b")).font(.footnote)
            if let u = a.url, let url = URL(string: u) { Link(tr("inv.link"), destination: url).font(.footnote.weight(.semibold)) }
        }
        .foregroundColor(Theme.danger)
        .padding(12).frame(maxWidth: .infinity, alignment: .leading).background(Theme.dangerBg).clipShape(RoundedRectangle(cornerRadius: 12))
    }

    private func moreCard(_ p: Product, _ per: PersonalResult) -> some View {
        Card {
            CardTitle("list.bullet", tr("more.title"))
            if p.isFood && p.hasNutrition {
                DisclosureGroup(tr("nut.title")) { NutritionTable(p: p) }.accessibilityIdentifier("more.nutrition")
            }
            if p.hasIngredients {
                DisclosureGroup(tr("more.ingredients", ["n": String(p.ingredientList.count)], n: p.ingredientList.count)) { IngredientsList(p: p) }
                    .accessibilityIdentifier("more.ingredients")
            }
            if p.kind != "pet" && p.scoreState != "not_applicable" {
                Button { showCompat = true } label: { Label(tr(Matcher.compatTitleKey(per)), systemImage: "person.fill.questionmark") }
                    .font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText).accessibilityIdentifier("more.why_you")
            }
            Button { showMethod = true } label: { Label(tr("more.method"), systemImage: "questionmark.circle") }
                .font(.subheadline.weight(.semibold)).foregroundColor(Theme.accentText)
        }
        .tint(Theme.accentText)
    }
}

struct PriceRange: View {
    let pr: PriceInfo
    var body: some View {
        GeometryReader { g in
            let span = max(pr.max - pr.min, 1)
            let x = CGFloat((pr.avg - pr.min) / span) * g.size.width
            ZStack(alignment: .leading) {
                Capsule().fill(Theme.greyBg).frame(height: 8)
                Capsule().fill(Theme.emerald.opacity(0.5)).frame(height: 8)
                Circle().fill(Theme.emeraldDark).frame(width: 14, height: 14).offset(x: min(max(x - 7, 0), g.size.width - 14))
            }
        }
        .frame(height: 16)
        .accessibilityElement(children: .ignore)
        .accessibilityLabel(tr("price.range_aria", ["a": Fmt.cop(pr.min), "b": Fmt.cop(pr.max), "c": Fmt.cop(pr.avg)]))
        HStack { Text(Fmt.cop(pr.min)); Spacer(); Text(Fmt.cop(pr.max)) }.font(.caption).foregroundColor(Theme.muted)
    }
}

struct NutritionTable: View {
    let p: Product
    @State private var perServing = false
    private let rows: [(String, String)] = [
        ("energy_kcal", "kcal"), ("fat_g", "g"), ("saturated_fat_g", "g"), ("trans_fat_g", "g"), ("carbohydrates_g", "g"), ("fiber_g", "g"),
        ("sugars_g", "g"), ("added_sugars_g", "g"), ("protein_g", "g"), ("sodium_mg", "mg"), ("vitamin_a_ug", "µg"), ("vitamin_d_ug", "µg"),
        ("iron_mg", "mg"), ("calcium_mg", "mg"), ("zinc_mg", "mg")
    ]
    var body: some View {
        let src = perServing ? p.perServing : p.per100
        VStack(alignment: .leading, spacing: 8) {
            if !p.perServing.isEmpty {
                Picker("", selection: $perServing) {
                    Text(p.liquid ? tr("nut.per100ml") : tr("nut.per100g")).tag(false)
                    Text(tr("nut.perserving", ["g": p.servingG.map { " (\(Int($0)) \(p.liquid ? "mL" : "g"))" } ?? ""])).tag(true)
                }.pickerStyle(.segmented)
            }
            ForEach(rows.filter { src[$0.0] != nil }, id: \.0) { r in
                let v = src[r.0] ?? 0
                let lv = Levels.level(r.0, p.per100[r.0], liquid: p.liquid)
                HStack(alignment: .firstTextBaseline) {
                    Text(tr("nut." + r.0)).font(.subheadline)
                    if let l = lv { Text(tr("lvl.\(l)")).font(.caption2.weight(.bold)).padding(.horizontal, 6).padding(.vertical, 2)
                        .background(l >= 3 ? Theme.dangerBg : (l == 2 ? Theme.warnBg : Theme.okBg)).foregroundColor(l >= 3 ? Theme.danger : (l == 2 ? Theme.warn : Theme.ok)).clipShape(Capsule()) }
                    Spacer()
                    Text("\(Fmt.num(v, lang: L10n.shared.current)) \(r.1)").font(.subheadline.weight(.semibold))
                }
                Divider()
            }
            Text(tr("nut.explain")).font(.footnote).foregroundColor(Theme.muted)
        }
        .padding(.top, 6)
    }
}

struct IngredientsList: View {
    let p: Product
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text(tr(p.isFood ? "ing.order" : "ing.order_other")).font(.footnote).foregroundColor(Theme.muted)
            ForEach(Array(p.ingredientList.enumerated()), id: \.offset) { _, ing in
                Text("• " + ing).font(.subheadline).fixedSize(horizontal: false, vertical: true)
            }
            if p.isFood && !p.additives.isEmpty {
                Divider()
                ForEach(Array(p.additives.enumerated()), id: \.offset) { _, a in
                    VStack(alignment: .leading, spacing: 2) {
                        Text("\(a.name) \(a.code.isEmpty ? "" : "(\(a.code))") · \(a.cls)").font(.subheadline.weight(.bold))
                            .foregroundColor(a.cls == "A3" ? Theme.danger : (a.cls == "A2" ? Theme.warn : Theme.ink))
                        if !a.note.isEmpty { Text(a.note).font(.footnote).foregroundColor(Theme.muted) }
                    }
                }
            }
        }
        .padding(.top, 6)
    }
}

/// "Why it does / doesn't fit you": one line per filter of the profile.
struct CompatView: View {
    let p: Product
    let per: PersonalResult
    @EnvironmentObject var store: AppStore
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        let rows = Matcher.compat(p, profile: store.profile, consent: store.consent)
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    if rows.isEmpty {
                        Text(tr("compat.none"))
                    } else {
                        ForEach(rows) { r in row(r) }
                        Text(tr("compat.traces")).font(.footnote).foregroundColor(Theme.muted)
                    }
                    Text(tr("alerts.doctor")).font(.footnote.weight(.semibold))
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(16)
            }
            .background(Theme.bg.ignoresSafeArea())
            .navigationTitle(tr(Matcher.compatTitleKey(per))).navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(tr("common.close")) { dismiss() }.accessibilityIdentifier("compat.close") } }
        }
    }
    private func row(_ r: CompatRow) -> some View {
        let label = r.key.hasPrefix("custom:") ? String(r.key.dropFirst(7)) : Options.shared.flagLabel(r.key)
        let why = r.reasons.isEmpty ? "" : ": " + r.reasons.prefix(3).joined(separator: ", ")
        let icon = r.kind == "ok" ? "checkmark.circle.fill" : (r.kind == "unk" ? "questionmark.circle.fill" : (r.kind == "bad" ? "octagon.fill" : "exclamationmark.triangle.fill"))
        let color = r.kind == "ok" ? Theme.ok : (r.kind == "unk" ? Theme.muted : (r.kind == "bad" ? Theme.danger : Theme.warn))
        return HStack(alignment: .firstTextBaseline, spacing: 10) {
            Image(systemName: icon).foregroundColor(color)
            VStack(alignment: .leading, spacing: 2) {
                Text(label).font(.subheadline.weight(.bold)).fixedSize(horizontal: false, vertical: true)
                Text(tr("compat." + r.kind) + why).font(.footnote).fixedSize(horizontal: false, vertical: true)
            }
        }
        .accessibilityElement(children: .combine)
    }
}

/// Add or remove the product from the named lists; create a new list.
struct ListPickerView: View {
    let p: Product
    @EnvironmentObject var store: AppStore
    @Environment(\.dismiss) private var dismiss
    @State private var name = ""
    var body: some View {
        let entry = ListEntry(ean: p.ean, name: p.name, brand: p.brand, img: p.images.first)
        NavigationStack {
            List {
                ForEach(store.lists) { l in
                    let has = l.items.contains { $0.ean == p.ean }
                    Button { store.lists = ProductList.toggling(store.lists, id: l.id, entry) } label: {
                        HStack(spacing: 12) {
                            Image(systemName: has ? "checkmark.circle.fill" : "plus.circle").foregroundColor(Theme.accentText)
                            VStack(alignment: .leading, spacing: 2) {
                                Text(l.name).font(.subheadline.weight(.bold)).foregroundColor(Theme.ink)
                                Text(tr("list.count", n: l.items.count)).font(.caption).foregroundColor(Theme.muted)
                            }
                        }
                    }
                    .accessibilityAddTraits(has ? .isSelected : [])
                    .accessibilityIdentifier("list.row")
                }
                HStack {
                    TextField(tr("list.new"), text: $name).accessibilityIdentifier("list.name")
                    Button(tr("list.create")) { store.lists = ProductList.adding(store.lists, name: name); name = "" }
                        .buttonStyle(QuietButtonStyle()).accessibilityIdentifier("list.create")
                }
            }
            .navigationTitle(tr("list.add_to")).navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(tr("common.close")) { dismiss() }.accessibilityIdentifier("list.close") } }
        }
    }
}

let sealRuleURL = "https://www.minsalud.gov.co/Normatividad_Nuevo/Resoluci%C3%B3n%20No.%202492de%202022.pdf"

/// Always says how solid the result is; the border style (solid, dashed, dotted) carries the level without colour.
struct ConfidenceBadge: View {
    let c: Confidence
    let action: () -> Void
    var body: some View {
        Button(action: action) {
            HStack(spacing: 6) {
                Image(systemName: c.level == "alta" ? "checkmark" : (c.level == "sin" ? "questionmark.circle" : "info.circle"))
                Text(tr(c.key)).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
            }
            .font(.footnote.weight(.bold)).foregroundColor(Theme.ink)
            .padding(.horizontal, 10).padding(.vertical, 6)
            .frame(minHeight: 44)
            .overlay(Capsule().stroke(Theme.ink, style: StrokeStyle(lineWidth: 1.5, dash: c.level == "alta" ? [] : (c.level == "media" ? [6, 4] : [2, 3]))))
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .accessibilityIdentifier("conf.badge")
    }
}

struct ConfidenceView: View {
    let p: Product
    var onContribute: () -> Void
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        let c = p.confidence
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    Text(tr(c.key)).font(.headline)
                    Text(tr("confd." + c.level + (p.isFood ? "" : "_other")))
                    if !c.missing.isEmpty { Text(tr("confd.missing", ["x": c.missing.map { tr("missing." + $0) }.joined(separator: tr("missing.and"))])) }
                    if let d = p.updatedAt, d.count >= 10 { Text(tr("confd.updated", ["d": String(d.prefix(10))])).font(.footnote).foregroundColor(Theme.muted) }
                    if c.contribute {
                        Button { onContribute() } label: { Label(tr("contrib.cta"), systemImage: "camera.fill") }
                            .buttonStyle(PrimaryButtonStyle()).accessibilityIdentifier("conf.contribute")
                    }
                }
                .frame(maxWidth: .infinity, alignment: .leading)
                .padding(16)
            }
            .navigationTitle(tr("confd.title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(tr("common.close")) { dismiss() } } }
        }
        .presentationDetents([.medium, .large])
    }
}

/// Server reasons are written in es-CO only.
struct WhyLangNote: View {
    var body: some View {
        if L10n.shared.current != "es-CO" { Text(tr("why.lang_note")).font(.footnote).foregroundColor(Theme.muted) }
    }
}

struct WhyList: View {
    let items: [WhyItem]
    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            ForEach(items) { it in
                HStack(alignment: .top, spacing: 10) {
                    Image(systemName: it.tone == "bad" ? "exclamationmark.triangle.fill" : (it.tone == "good" ? "checkmark.circle.fill" : "info.circle.fill"))
                        .foregroundColor(it.tone == "bad" ? Theme.danger : (it.tone == "good" ? Theme.ok : Theme.ink))
                    VStack(alignment: .leading, spacing: 3) {
                        Text(it.title).font(.subheadline.weight(.bold)).foregroundColor(Theme.ink).fixedSize(horizontal: false, vertical: true)
                        if let d = it.detail { Text(d).font(.footnote).foregroundColor(Theme.ink).fixedSize(horizontal: false, vertical: true) }
                        if let src = it.source {
                            if let u = it.sourceURL {
                                Link(destination: u) { Text(tr("why.source") + " " + src).underline().multilineTextAlignment(.leading) }
                                    .font(.footnote).foregroundColor(Theme.accentText)
                            } else {
                                Text(tr("why.source") + " " + src).font(.footnote).foregroundColor(Theme.muted).fixedSize(horizontal: false, vertical: true)
                            }
                        }
                    }
                    Spacer(minLength: 0)
                }
            }
        }
    }
}

struct WhyView: View {
    let items: [WhyItem]
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    WhyLangNote()
                    WhyList(items: items)
                    Text(tr("disc.neutral")).font(.footnote).foregroundColor(Theme.muted)
                }
                .padding(16)
            }
            .navigationTitle(tr("why.title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(tr("common.close")) { dismiss() } } }
        }
    }
}

struct MethodView: View {
    let p: Product
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 12) {
                    if ["care", "clean", "supp", "pet"].contains(p.kind) { nonFood } else { food }
                }
                .padding(16)
            }
            .navigationTitle(tr("method.title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(tr("common.close")) { dismiss() } } }
        }
    }

    @ViewBuilder
    private var nonFood: some View {
        Text(tr("method.intro_" + p.kind))
        if let items = p.why?.items, !items.isEmpty {
            Text(tr("why.title")).font(.headline)
            WhyLangNote()
            WhyList(items: items)
        } else { Text(tr("method.noparts")).foregroundColor(Theme.muted) }
        Text(tr("method.opinion")).font(.footnote).foregroundColor(Theme.muted)
        Text(tr("disc.neutral")).font(.footnote).foregroundColor(Theme.muted)
    }

    @ViewBuilder
    private var food: some View {
        Text(tr("method.intro"))
        if let s = p.score, !s.parts.isEmpty {
            Text(tr("method.parts")).font(.headline)
            ForEach(Array(s.parts.enumerated()), id: \.offset) { _, part in
                HStack { Text(tr("method.part." + part.0)); Spacer(); Text("\(Int(part.1.rounded()))/100").bold() }
                ProgressView(value: min(max(part.1, 0), 100), total: 100).tint(Theme.emerald)
            }
        } else { Text(tr("method.noparts")).foregroundColor(Theme.muted) }
        let gb = Levels.goodBad(p, lang: L10n.shared.current)
        let costs = gb.bad.map { $0.text + ($0.value.isEmpty ? "" : " · " + $0.value) }
        let adds = p.additives.filter { $0.cls == "A2" || $0.cls == "A3" }.map { tr("gb.bad.additive", ["x": $0.name]) }
        Text(tr("method.costs")).font(.headline)
        if costs.isEmpty && adds.isEmpty { Text(tr("method.nocosts")).foregroundColor(Theme.muted) }
        ForEach(costs + adds, id: \.self) { Text("• " + $0) }
        Text(tr("method.improve")).font(.headline)
        Text(costs.isEmpty && adds.isEmpty ? tr("method.improve_none") : tr("method.improve_body"))
        if let items = p.why?.items, !items.isEmpty {
            Text(tr("why.title")).font(.headline)
            WhyLangNote()
            WhyList(items: items)
        }
        Text(tr("method.opinion")).font(.footnote).foregroundColor(Theme.muted)
        Text(tr("method.lifestyle")).font(.footnote).foregroundColor(Theme.muted)
        Text(tr("disc.neutral")).font(.footnote).foregroundColor(Theme.muted)
    }
}

struct StoresView: View {
    let p: Product
    @Environment(\.dismiss) private var dismiss
    var body: some View {
        NavigationStack {
            List {
                ForEach(Array((p.price?.stores ?? []).enumerated()), id: \.offset) { _, s in
                    let stale = s.status == "stale"
                    VStack(alignment: .leading, spacing: 3) {
                        HStack { Text(prettyStore(s.store)).font(.headline); Spacer(); Text(Fmt.cop(s.price)).font(.headline) }
                        Text(stale ? tr("stores.stale") : tr("price.seen", ["d": s.days.map { $0 == 0 ? tr("price.today") : tr("price.ago", n: $0) } ?? ""]))
                            .font(.footnote).foregroundColor(Theme.muted)
                        if let u = s.perUnit { Text(tr("price.pum", ["p": Fmt.cop(u), "u": s.unitLabel ?? "kg"])).font(.footnote).foregroundColor(Theme.muted) }
                        if let l = s.link, !stale, let url = URL(string: l) { Link(tr("stores.source", ["s": prettyStore(s.store)]), destination: url).font(.footnote) }
                    }
                    .opacity(stale ? 0.55 : 1)
                }
                Text(tr("stores.rules")).font(.footnote).foregroundColor(Theme.muted)
            }
            .navigationTitle(tr("stores.title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .confirmationAction) { Button(tr("common.close")) { dismiss() } } }
        }
    }
}

struct AlternativesCard: View {
    let ean: String
    @EnvironmentObject var store: AppStore
    @State private var mode = "easy"
    @State private var result: AltResult?
    @State private var loading = true
    @State private var offline = false
    @State private var failed = false

    var body: some View {
        Card {
            CardTitle("leaf.fill", tr("alt.title"))
            Picker(tr("alt.mode"), selection: $mode) {
                Text(tr("alt.mode.easy")).tag("easy")
                Text(tr("alt.mode.score")).tag("score")
            }.pickerStyle(.segmented)
            if loading { ProgressView().frame(maxWidth: .infinity) }
            else if offline { Text(tr("alt.offline")).foregroundColor(Theme.muted) }
            else if failed { Text(tr("alt.err")).foregroundColor(Theme.muted) }
            else if let r = result {
                if r.items.isEmpty { Text(r.reason == "already_good" ? tr("alt.already_good") : tr("alt.empty")) }
                else {
                    Text(tr("alt.note")).font(.footnote).foregroundColor(Theme.muted)
                    ScrollView(.horizontal, showsIndicators: false) {
                        LazyHStack(alignment: .top, spacing: 12) {
                            ForEach(r.items) { a in
                                NavigationLink(value: a.ean) { altCard(a) }.buttonStyle(.plain)
                            }
                        }
                    }
                }
            }
        }
        .task(id: mode) { await load() }
    }

    private func load() async {
        loading = true; offline = false; failed = false
        var (r, off) = await API.alternatives(ean, mode: mode)
        // The server does not know a guest's profile: every swap is checked against it before it is shown.
        if var res = r, store.profile.filterCount(consent: store.consent) > 0 {
            var safe: [AltItem] = []
            for a in res.items {
                if let fit = await API.fetchFit(a.ean, profile: store.profile, consent: store.consent),
                   !fit.hardFail, fit.rows.isEmpty, fit.unknown.isEmpty { safe.append(a) }
            }
            res.items = safe
            r = res
        }
        offline = off; failed = (r == nil && !off); result = r
        loading = false
    }

    private func altCard(_ a: AltItem) -> some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(alignment: .top, spacing: 8) {
                Thumb(raw: a.images, size: 56)
                VStack(alignment: .leading, spacing: 2) {
                    Text(a.name).font(.subheadline.weight(.bold)).lineLimit(3).foregroundColor(Theme.ink)
                    Text(a.brand).font(.caption).foregroundColor(Theme.muted)
                }
            }
            HStack(spacing: 6) {
                Image(systemName: Theme.bandIcon(a.band))
                Text("\(a.score.map { String($0) } ?? "") \(tr("band." + a.band))").font(.caption.weight(.bold))
            }
            .padding(.horizontal, 8).padding(.vertical, 4)
            .background(Theme.bandColor(a.band)).foregroundColor(Theme.onBand(a.band)).clipShape(Capsule())
            if let l = a.label { Text(l).font(.caption2.weight(.bold)).foregroundColor(Theme.accentText) }
            if !a.reason.isEmpty { Text(a.reason).font(.caption).foregroundColor(Theme.ink).lineLimit(4) }
            if let pr = a.price {
                Text(Fmt.cop(pr) + (a.cheaperBy > 0 ? " · " + tr("alt.cheaper", ["s": Fmt.cop(a.cheaperBy)]) : "")).font(.caption.weight(.semibold)).foregroundColor(Theme.ink)
            }
        }
        .padding(12)
        .frame(width: 230, alignment: .topLeading)
        .background(Theme.surface2).clipShape(RoundedRectangle(cornerRadius: 14))
    }
}

struct UnknownView: View {
    let ean: String
    let offline: Bool
    var onReload: () -> Void = {}
    @EnvironmentObject var store: AppStore
    @State private var note = ""
    @State private var sent = false
    @State private var webFailed = false
    var body: some View {
        if !offline && !webFailed, let url = URL(string: API.base + "/contribute.html?ean=" + ean) {
            // Server-delivered screen: photos of the label -> on-device text reading -> server parses, scores and stores. Updates without a reinstall.
            WebScreen(url: url, onDone: { onReload() }, onClose: { store.sheet = nil }, onFail: { webFailed = true })
                .frame(minHeight: 620)
        } else {
            legacy
        }
    }
    private var legacy: some View {
        VStack(alignment: .leading, spacing: 12) {
            Image(systemName: "questionmark.circle.fill").font(.system(size: 44)).foregroundColor(Theme.muted)
            Text(tr("unknown.title")).font(.title3.bold())
            Text(offline ? tr("unknown.offline") : tr("unknown.body")).foregroundColor(Theme.muted)
            Text(tr("unknown.code", ["ean": ean])).font(.footnote).foregroundColor(Theme.muted)
            Text(tr("unknown.note")).font(.subheadline)
            TextField("", text: $note).textFieldStyle(.roundedBorder)
            Text(tr("unknown.note_help")).font(.footnote).foregroundColor(Theme.muted)
            Button {
                Task {
                    let ok = await API.scanMiss(ean, note: note)
                    sent = true
                    store.showToast(ok ? tr("unknown.thanks") : tr("unknown.queued_offline"))
                }
            } label: { Label(tr("unknown.notify"), systemImage: "plus") }
                .buttonStyle(PrimaryButtonStyle()).disabled(sent)
            Button { store.sheet = nil; store.tab = .search } label: { Label(tr("unknown.search"), systemImage: "magnifyingglass") }
                .buttonStyle(QuietButtonStyle())
        }
    }
}

struct ReportView: View {
    let ean: String
    @EnvironmentObject var store: AppStore
    @Environment(\.dismiss) private var dismiss
    @State private var text = ""
    @State private var busy = false
    var body: some View {
        NavigationStack {
            Form {
                Section(header: Text(tr("report.label")), footer: Text(tr("report.help"))) {
                    TextEditor(text: $text).frame(minHeight: 120)
                }
                Section {
                    Button(tr("report.send")) {
                        busy = true
                        Task {
                            let ok = await API.report(ean, text: text.trimmingCharacters(in: .whitespacesAndNewlines))
                            busy = false
                            store.showToast(ok ? tr("report.thanks") : tr("err.body"))
                            if ok { dismiss() }
                        }
                    }.disabled(busy || text.trimmingCharacters(in: .whitespacesAndNewlines).count < 3)
                }
            }
            .navigationTitle(tr("report.title"))
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(tr("common.cancel")) { dismiss() } } }
        }
    }
}
