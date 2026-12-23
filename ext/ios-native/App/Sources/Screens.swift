import SwiftUI

@main
struct AlphaDogApp: App {
    @StateObject private var store = AppStore()
    @State private var splash = true
    var body: some Scene {
        WindowGroup {
            ZStack {
                RootView()
                    .environmentObject(store)
                if splash { SplashView().transition(.opacity).zIndex(1) }
            }
            .preferredColorScheme(store.colorScheme)
            .tint(Theme.emerald)
            .task {
                let t0 = Date()
                await store.refreshConfig()
                let left = (AppConfig.hasLaunchFlag("-slowSplash") ? 8.0 : 1.6) - Date().timeIntervalSince(t0)
                if left > 0 { try? await Task.sleep(nanoseconds: UInt64(left * 1_000_000_000)) }
                withAnimation(.easeOut(duration: 0.35)) { splash = false }
            }
        }
    }
}

struct RootView: View {
    @EnvironmentObject var store: AppStore

    var body: some View {
        ZStack(alignment: .bottom) {
            TabView(selection: $store.tab) {
                HomeView().tabItem { Label(tr("nav.home"), systemImage: "house.fill") }.tag(AppTab.home)
                ScanView().tabItem { Label(tr("nav.scan"), systemImage: "barcode.viewfinder") }.tag(AppTab.scan)
                SearchView().tabItem { Label(tr("nav.search"), systemImage: "magnifyingglass") }.tag(AppTab.search)
                HistoryView().tabItem { Label(tr("nav.history"), systemImage: "clock.fill") }.tag(AppTab.history)
                SettingsView().tabItem { Label(tr("nav.profile"), systemImage: "person.crop.circle") }.tag(AppTab.profile)
            }
            .id(store.langTick)
            if let t = store.toast {
                Text(t).font(.subheadline.weight(.semibold)).foregroundColor(Theme.onEmerald)
                    .padding(.horizontal, 16).padding(.vertical, 10).background(Theme.emeraldDark).clipShape(Capsule())
                    .padding(.bottom, 90).transition(.opacity)
                    .accessibilityIdentifier("toast")
            }
        }
        .animation(.easeInOut(duration: 0.2), value: store.toast)
        .sheet(item: $store.sheet) { item in
            NavigationStack {
                ResultView(ean: item.ean, fromScan: item.fromScan)
                    .navigationDestination(for: String.self) { ResultView(ean: $0, fromScan: false) }
                    .toolbar { ToolbarItem(placement: .cancellationAction) { Button(tr("common.close")) { store.sheet = nil }.accessibilityIdentifier("result.close") } }
            }
            .environmentObject(store)
        }
        .fullScreenCover(isPresented: $store.showOnboarding) { ProfileEditor(onboarding: true).environmentObject(store) }
        .fullScreenCover(isPresented: $store.showIntro) { IntroView().environmentObject(store) }
    }
}

// MARK: - Splash

struct SplashView: View {
    @State private var pulse = false
    var body: some View {
        ZStack {
            Theme.bg.ignoresSafeArea()
            VStack(spacing: 18) {
                Spacer()
                Image("Logo").resizable().scaledToFit().frame(width: 132, height: 132)
                    .scaleEffect(pulse ? 1.04 : 0.97).accessibilityHidden(true)
                Text(tr("app.name")).font(.largeTitle.weight(.heavy)).foregroundColor(Theme.emeraldDark)
                    .multilineTextAlignment(.center).accessibilityIdentifier("splash.name")
                Text(tr("app.line")).font(.title3).foregroundColor(Theme.ink).multilineTextAlignment(.center)
                    .padding(.horizontal, 32)
                Spacer()
                ProgressView().tint(Theme.emerald).padding(.bottom, 48)
            }
        }
        .onAppear { withAnimation(.easeInOut(duration: 0.9).repeatForever(autoreverses: true)) { pulse = true } }
    }
}

// MARK: - Intro

struct IntroView: View {
    @EnvironmentObject var store: AppStore
    var body: some View {
        VStack(spacing: 18) {
            Spacer()
            Image("Logo").resizable().scaledToFit().frame(width: 120, height: 120).accessibilityHidden(true)
            Text(tr("app.name")).font(.largeTitle.weight(.heavy)).foregroundColor(Theme.emeraldDark).multilineTextAlignment(.center)
            Text(tr("welcome.sub")).font(.title3).foregroundColor(Theme.ink).multilineTextAlignment(.center)
            Text(tr("app.line")).font(.subheadline).foregroundColor(Theme.muted).multilineTextAlignment(.center)
            Spacer()
            Button { store.finishIntro(); store.tab = .scan } label: { Label(tr("welcome.scan"), systemImage: "barcode.viewfinder") }
                .buttonStyle(PrimaryButtonStyle()).accessibilityIdentifier("intro.scan")
            Button { store.finishIntro(); store.open(store.config.demoEans.first ?? "7702001082131") } label: { Text(tr("native.try_example")) }
                .buttonStyle(QuietButtonStyle()).accessibilityIdentifier("try.example")
            Button { store.finishIntro(); store.showOnboarding = true } label: { Text(tr("welcome.personalize")) }
                .buttonStyle(QuietButtonStyle()).accessibilityIdentifier("intro.personalize")
        }
        .padding(24)
        .background(Theme.bg.ignoresSafeArea())
    }
}

// MARK: - Home

struct HistoryRow: View {
    let item: HistoryItem
    var body: some View {
        HStack(spacing: 12) {
            Thumb(raw: item.img.map { [$0] } ?? [], size: 52)
            VStack(alignment: .leading, spacing: 2) {
                Text(item.name.niceName(brand: item.brand)).font(.subheadline.weight(.semibold)).foregroundColor(Theme.ink).lineLimit(2)
                if !item.brand.isEmpty { Text(item.brand).font(.caption).foregroundColor(Theme.muted) }
            }
            Spacer(minLength: 4)
            if let s = item.score {
                Text("\(s)").font(.subheadline.weight(.bold)).padding(.horizontal, 10).padding(.vertical, 4)
                    .background(Theme.bandColor(item.band)).foregroundColor(Theme.onBand(item.band)).clipShape(Capsule())
                    .accessibilityLabel("\(s) \(tr("band." + item.band))")
            }
        }
        .contentShape(Rectangle())
    }
}

struct HomeView: View {
    @EnvironmentObject var store: AppStore
    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    if let b = store.bannerText {
                        Button { store.openUpdate() } label: {
                        Text(b).font(.subheadline.weight(.semibold)).padding(12).frame(maxWidth: .infinity, alignment: .leading)
                            .background(Theme.warnBg).foregroundColor(Theme.warn).clipShape(RoundedRectangle(cornerRadius: 12))
                            .accessibilityIdentifier("update.banner")
                        }.buttonStyle(.plain)
                    }
                    HStack(spacing: 10) {
                        Image("Logo").resizable().scaledToFit().frame(width: 44, height: 44).accessibilityHidden(true)
                        Text(tr("home.title")).font(.title2.weight(.heavy)).foregroundColor(Theme.ink)
                    }
                    Card {
                        Text(tr("home.cta_t")).font(.headline)
                        Text(tr("home.cta_b")).font(.subheadline).foregroundColor(Theme.muted)
                        Button { store.tab = .scan } label: { Label(tr("nav.scan"), systemImage: "barcode.viewfinder") }
                            .buttonStyle(PrimaryButtonStyle()).accessibilityIdentifier("home.scan")
                        Button { store.open(store.config.demoEans.first ?? "7702001082131") } label: { Text(tr("native.try_example")) }
                            .buttonStyle(QuietButtonStyle()).accessibilityIdentifier("try.example.home")
                    }
                    Card {
                        CardTitle("person.fill", tr("home.profile"))
                        let n = store.profile.filterCount(consent: store.consent)
                        Text(n > 0 ? tr("home.filters", n: n) : tr("home.noprofile")).font(.subheadline).foregroundColor(Theme.muted)
                        Button { store.showOnboarding = true } label: { Text(tr("home.edit_profile")) }.buttonStyle(QuietButtonStyle())
                    }
                    CardRecent()
                    Card {
                        CardTitle("lightbulb.fill", tr("home.tip_t"))
                        Text(tr("home.tip_b")).font(.subheadline).foregroundColor(Theme.muted)
                    }
                }
                .padding(16)
            }
            .background(Theme.bg.ignoresSafeArea())
            .navigationTitle(tr("app.name"))
            .navigationBarTitleDisplayMode(.inline)
        }
    }
}

struct CardRecent: View {
    @EnvironmentObject var store: AppStore
    var body: some View {
        Card {
            HStack { CardTitle("clock.fill", tr("home.recent")); Spacer()
                if !store.history.isEmpty { Button(tr("home.see_all")) { store.tab = .history }.font(.subheadline) } }
            if store.history.isEmpty {
                Text(tr("home.empty_t")).font(.subheadline.weight(.semibold))
                Text(tr("home.empty_b")).font(.subheadline).foregroundColor(Theme.muted)
            } else {
                ForEach(store.history.prefix(5)) { it in
                    Button { store.open(it.ean) } label: { HistoryRow(item: it) }.buttonStyle(.plain)
                }
            }
        }
    }
}

// MARK: - Search

struct SearchView: View {
    @EnvironmentObject var store: AppStore
    @State private var q = ""
    @State private var results: [SearchItem] = []
    @State private var offline = false
    @State private var searched = false
    @State private var busy = false

    var body: some View {
        NavigationStack {
            List {
                if offline {
                    Text(tr("search.offline_t")).font(.headline)
                    Text(tr("search.offline_b")).foregroundColor(Theme.muted)
                } else if q.trimmingCharacters(in: .whitespaces).count < 2 {
                    Text(tr("search.start_t")).font(.headline)
                    Text(tr("search.start_b")).foregroundColor(Theme.muted)
                } else {
                    if q.filter({ $0.isNumber }).count == q.count && q.count >= 8 {
                        Button { store.open(q) } label: { Label(tr("search.open_code", ["c": q]), systemImage: "barcode") }
                    }
                    if busy { ProgressView() }
                    else if searched && results.isEmpty {
                        Text(tr("search.none_t")).font(.headline)
                        Text(tr("search.none_b")).foregroundColor(Theme.muted)
                    }
                    ForEach(results) { r in
                        Button { store.open(r.ean) } label: {
                            HStack(spacing: 12) {
                                Thumb(raw: r.images, size: 52)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(r.name).font(.subheadline.weight(.semibold)).foregroundColor(Theme.ink).lineLimit(2)
                                    Text([r.brand, r.quantity].filter { !$0.isEmpty }.joined(separator: " · ")).font(.caption).foregroundColor(Theme.muted)
                                }
                            }
                        }
                        .accessibilityIdentifier("search.result")
                    }
                }
            }
            .listStyle(.plain)
            .navigationTitle(tr("nav.search"))
            .navigationBarTitleDisplayMode(.inline)
            .safeAreaInset(edge: .top) {
                HStack {
                    Image(systemName: "magnifyingglass").foregroundColor(Theme.muted)
                    TextField(tr("search.ph"), text: $q)
                        .textInputAutocapitalization(.never).disableAutocorrection(true).submitLabel(.search)
                        .accessibilityIdentifier("search.field")
                    if !q.isEmpty { Button { q = "" } label: { Image(systemName: "xmark.circle.fill").foregroundColor(Theme.muted) }.accessibilityLabel(tr("common.close")) }
                }
                .padding(12).background(Theme.surface2).clipShape(RoundedRectangle(cornerRadius: 12)).padding(.horizontal, 16).padding(.vertical, 6)
                .background(Theme.bg)
            }
            .task(id: q) {
                let term = q.trimmingCharacters(in: .whitespaces)
                if term.count < 2 { results = []; searched = false; offline = false; return }
                try? await Task.sleep(nanoseconds: 350_000_000)
                if Task.isCancelled { return }
                busy = true
                let r = await API.search(term)
                if Task.isCancelled { return }
                results = r.items; offline = r.offline; searched = true; busy = false
            }
        }
    }
}

// MARK: - History & favourites

struct HistoryView: View {
    @EnvironmentObject var store: AppStore
    @State private var tab = 0      // 0 history, 1 favourites, 2 lists
    var body: some View {
        NavigationStack {
            VStack(spacing: 0) {
                Picker("", selection: $tab) {
                    Text(tr("hist.history")).tag(0)
                    Text(tr("hist.favs")).tag(1)
                    Text(tr("hist.lists")).tag(2)
                }
                .pickerStyle(.segmented).padding(16)
                .accessibilityIdentifier("hist.picker")
                let favs = tab == 1
                let items = favs ? store.favorites : store.history
                if tab == 2 {
                    ListsView()
                } else if items.isEmpty {
                    VStack(spacing: 8) {
                        Spacer()
                        Text(tr(favs ? "fav.empty_t" : "hist.empty_t")).font(.headline)
                        Text(tr(favs ? "fav.empty_b" : "hist.empty_b")).foregroundColor(Theme.muted).multilineTextAlignment(.center)
                        Spacer()
                    }.padding(24)
                } else {
                    List {
                        ForEach(items) { it in
                            Button { store.open(it.ean) } label: { HistoryRow(item: it) }.buttonStyle(.plain)
                        }
                        .onDelete { idx in
                            let ids = idx.map { items[$0].ean }
                            if favs { store.favorites.removeAll { ids.contains($0.ean) } } else { store.history.removeAll { ids.contains($0.ean) } }
                        }
                        if !favs {
                            Button(role: .destructive) { store.history = [] } label: { Text(tr("hist.clear")) }
                        }
                    }
                    .listStyle(.plain)
                }
            }
            .background(Theme.bg.ignoresSafeArea())
            .navigationTitle(tr("nav.history"))
            .navigationBarTitleDisplayMode(.inline)
        }
    }
}

struct ListsView: View {
    @EnvironmentObject var store: AppStore
    var body: some View {
        List {
            ForEach(store.lists) { l in
                Section {
                    if l.items.isEmpty { Text(tr("list.empty")).foregroundColor(Theme.muted) }
                    ForEach(l.items) { e in
                        Button { store.open(e.ean) } label: {
                            HStack(spacing: 12) {
                                Thumb(raw: e.img.map { [$0] } ?? [], size: 52)
                                VStack(alignment: .leading, spacing: 2) {
                                    Text(e.name.niceName(brand: e.brand)).font(.subheadline.weight(.semibold)).foregroundColor(Theme.ink).lineLimit(2)
                                    if !e.brand.isEmpty { Text(e.brand).font(.caption).foregroundColor(Theme.muted) }
                                }
                            }
                        }
                        .buttonStyle(.plain)
                        .accessibilityIdentifier("list.item")
                    }
                    .onDelete { idx in
                        guard let i = store.lists.firstIndex(where: { $0.id == l.id }) else { return }
                        store.lists[i].items.remove(atOffsets: idx)
                    }
                } header: { Text(l.name) }
            }
        }
        .listStyle(.insetGrouped)
    }
}

// MARK: - Settings

struct SettingsView: View {
    @EnvironmentObject var store: AppStore
    @State private var confirmDelete = false
    @State private var showMethod = false

    var body: some View {
        NavigationStack {
            Form {
                Section {
                    let n = store.profile.filterCount(consent: store.consent)
                    Text(n > 0 ? tr("home.filters", n: n) : tr("home.noprofile")).font(.subheadline)
                    Button(tr("home.edit_profile")) { store.showOnboarding = true }.accessibilityIdentifier("settings.edit_profile")
                    if store.consent {
                        Button(tr("ob.cons.withdraw")) { store.setConsent(false); store.showToast(tr("set.consent_off")) }
                    } else {
                        Text(tr("set.no_consent")).font(.footnote).foregroundColor(Theme.muted)
                    }
                } header: { Text(tr("set.restrictions")) }

                Section {
                    Picker(tr("native.pick_lang"), selection: $store.langPref) {
                        Text(tr("native.auto")).tag("auto")
                        ForEach(L10n.codes, id: \.self) { Text(L10n.names[$0] ?? $0).tag($0) }
                    }
                    .accessibilityIdentifier("settings.language")
                } header: { Text(tr("set.language")) }

                Section {
                    Picker(tr("set.theme"), selection: $store.theme) {
                        Text(tr("set.theme.auto")).tag("auto")
                        Text(tr("set.theme.light")).tag("light")
                        Text(tr("set.theme.dark")).tag("dark")
                    }
                    VStack(alignment: .leading, spacing: 4) {
                        Text(tr("set.textsize")).font(.subheadline.weight(.semibold))
                        Text(tr("set.textsize_help")).font(.footnote).foregroundColor(Theme.muted)
                    }
                } header: { Text(tr("set.appearance")) }

                Section {
                    Button(tr("set.method_btn")) { showMethod = true }
                    Button(role: .destructive) { confirmDelete = true } label: { Text(tr("set.delete")) }
                        .accessibilityIdentifier("settings.delete")
                    Text(tr("set.delete_help")).font(.footnote).foregroundColor(Theme.muted)
                } header: { Text(tr("set.privacy")) }

                Section {
                    HStack { Text(tr("native.version")); Spacer(); Text("\(AppConfig.version) (\(AppConfig.build))").foregroundColor(Theme.muted) }
                        .accessibilityIdentifier("settings.version")
                    HStack { Text(tr("native.updated")); Spacer()
                        Text(store.config.updatedAt.isEmpty ? tr("native.never") : String(store.config.updatedAt.prefix(16)).replacingOccurrences(of: "T", with: " "))
                            .foregroundColor(Theme.muted) }
                    Text(tr("disc.neutral")).font(.footnote).foregroundColor(Theme.muted)
                    Text(tr("disc.short")).font(.footnote).foregroundColor(Theme.muted)
                } header: { Text(tr("native.about")) }
            }
            .navigationTitle(tr("nav.profile"))
            .navigationBarTitleDisplayMode(.inline)
            .alert(tr("set.delete"), isPresented: $confirmDelete) {
                Button(tr("set.delete_yes"), role: .destructive) { store.deleteAll() }
                Button(tr("common.cancel"), role: .cancel) {}
            } message: { Text(tr("set.delete_confirm")) }
            .sheet(isPresented: $showMethod) {
                NavigationStack {
                    ScrollView { VStack(alignment: .leading, spacing: 10) {
                        Text(tr("method.intro")); Text(tr("method.how")); Text(tr("method.lifestyle")).foregroundColor(Theme.muted); Text(tr("disc.neutral")).foregroundColor(Theme.muted)
                    }.padding(16) }
                    .navigationTitle(tr("method.title")).navigationBarTitleDisplayMode(.inline)
                    .toolbar { ToolbarItem(placement: .confirmationAction) { Button(tr("common.close")) { showMethod = false } } }
                }
            }
        }
    }
}

// MARK: - Profile editor / onboarding

struct ProfileEditor: View {
    let onboarding: Bool
    @EnvironmentObject var store: AppStore
    @Environment(\.dismiss) private var dismiss
    @State private var draft = Profile()
    @State private var step = 0
    @State private var more = false
    @State private var q = ""
    @State private var custom = ""
    @State private var severeInfo = false
    @State private var warned = false

    private var steps: [String] {
        var s = ["allergies", "intolerances", "diets", "conditions"]
        if store.consent { s.append("skin") }
        s.append("payoff")
        return s
    }

    var body: some View {
        NavigationStack {
            ScrollView {
                VStack(alignment: .leading, spacing: 14) {
                    Text(tr("ob.section", ["i": String(step + 1), "n": String(steps.count)])).font(.footnote).foregroundColor(Theme.muted)
                    ProgressView(value: Double(step + 1), total: Double(steps.count)).tint(Theme.emerald)
                    Text(tr("ob." + steps[min(step, steps.count - 1)] + ".title")).font(.title.weight(.heavy)).foregroundColor(Theme.ink)
                        .accessibilityAddTraits(.isHeader)
                    stepBody
                    HStack {
                        if step > 0 { Button { go(step - 1) } label: { Label(tr("common.back"), systemImage: "chevron.left") }.buttonStyle(QuietButtonStyle()) }
                        Spacer()
                        if step < steps.count - 1 {
                            Button(tr("common.skip")) { go(step + 1) }.buttonStyle(QuietButtonStyle())
                            Button(tr("common.next")) { go(step + 1) }.buttonStyle(PrimaryButtonStyle()).frame(maxWidth: 160).accessibilityIdentifier("ob.next")
                        }
                    }
                }
                .padding(16)
            }
            .background(Theme.bg.ignoresSafeArea())
            .navigationBarTitleDisplayMode(.inline)
            .toolbar { ToolbarItem(placement: .cancellationAction) { Button(tr("ob.exit")) { finish() }.accessibilityIdentifier("ob.exit") } }
        }
        .onAppear { draft = store.profile }
        .alert(tr("ob.severe_t"), isPresented: $severeInfo) { Button(tr("ob.understood")) {} } message: { Text(tr("ob.severe_b")) }
    }

    private func go(_ n: Int) {
        store.profile = draft
        step = max(0, min(steps.count - 1, n)); more = false; q = ""
    }
    private func finish() { draft.done = true; store.profile = draft; dismiss(); store.showOnboarding = false }

    @ViewBuilder
    private var stepBody: some View {
        switch steps[min(step, steps.count - 1)] {
        case "allergies": layer("allergies")
        case "intolerances": layer("intolerances")
        case "diets": layer("diets")
        case "conditions": conditions
        case "skin": skin
        default: payoff
        }
    }

    private func isOn(_ layer: String, _ k: String) -> Bool {
        switch layer {
        case "allergies": return draft.allergies[k] != nil
        case "intolerances": return draft.intolerances.contains(k)
        case "diets": return draft.diets.contains(k)
        default: return draft.conditions.contains(k)
        }
    }
    private func toggle(_ layer: String, _ k: String) {
        switch layer {
        case "allergies":
            if draft.allergies[k] != nil { draft.allergies[k] = nil } else { draft.allergies[k] = "severe"; if !warned { warned = true; severeInfo = true } }
        case "intolerances": if let i = draft.intolerances.firstIndex(of: k) { draft.intolerances.remove(at: i) } else { draft.intolerances.append(k) }
        case "diets": if let i = draft.diets.firstIndex(of: k) { draft.diets.remove(at: i) } else { draft.diets.append(k) }
        default: if let i = draft.conditions.firstIndex(of: k) { draft.conditions.remove(at: i) } else { draft.conditions.append(k) }
        }
    }

    private func chips(_ layer: String, _ keys: [String]) -> some View {
        FlowLayout(spacing: 8) {
            ForEach(keys, id: \.self) { k in
                Button { toggle(layer, k) } label: {
                    Chip(text: Options.shared.emoji(layer, k) + " " + Options.shared.label(layer, k), on: isOn(layer, k))
                }
                .buttonStyle(.plain)
                .accessibilityAddTraits(isOn(layer, k) ? .isSelected : [])
                .accessibilityIdentifier("chip." + layer + "." + k)
            }
        }
    }

    private func layer(_ name: String) -> some View {
        let L = Options.shared.layers[name]
        let all = (L?.top ?? []) + (L?.more ?? [])
        let keys: [String] = !q.isEmpty ? all.filter { Options.shared.label(name, $0).lowercased().contains(q.lowercased()) } : (more ? all : (L?.top ?? []))
        return VStack(alignment: .leading, spacing: 12) {
            Text(tr("ob." + name + ".why")).foregroundColor(Theme.muted)
            TextField(tr("ob.search_more"), text: $q).textFieldStyle(.roundedBorder)
            chips(name, keys)
            if keys.isEmpty { Text(tr("ob.none_found")).foregroundColor(Theme.muted) }
            if q.isEmpty && !(L?.more ?? []).isEmpty {
                Button { more.toggle() } label: { Label(more ? tr("ob.less") : tr("ob.more"), systemImage: more ? "chevron.up" : "plus") }.buttonStyle(QuietButtonStyle())
            }
            if name == "allergies" && !draft.allergies.isEmpty {
                Card {
                    Text(tr("ob.severity")).font(.headline)
                    Text(tr("ob.traces_q")).font(.footnote).foregroundColor(Theme.muted)
                    ForEach(draft.allergies.keys.sorted(), id: \.self) { k in
                        HStack {
                            Text(Options.shared.emoji("allergies", k) + " " + Options.shared.label("allergies", k)).font(.subheadline.weight(.semibold))
                            Spacer()
                            Picker("", selection: Binding(get: { draft.allergies[k] ?? "severe" }, set: { draft.allergies[k] = $0 })) {
                                Text(tr("ob.sev.severe")).tag("severe")
                                Text(tr("ob.sev.intolerance")).tag("intolerance")
                                Text(tr("ob.sev.preference")).tag("preference")
                            }.pickerStyle(.menu)
                        }
                    }
                }
                Card {
                    Text(tr("ob.custom")).font(.headline)
                    HStack {
                        TextField(tr("ob.custom_ph"), text: $custom).textFieldStyle(.roundedBorder)
                        Button(tr("ob.custom_add")) {
                            let v = custom.trimmingCharacters(in: .whitespaces)
                            if v.count >= 3 && !draft.custom.contains(v) { draft.custom.append(v) }
                            custom = ""
                        }.buttonStyle(QuietButtonStyle())
                    }
                    FlowLayout(spacing: 8) {
                        ForEach(draft.custom, id: \.self) { c in
                            Button { draft.custom.removeAll { $0 == c } } label: { Chip(text: c + " ✕", on: true) }.buttonStyle(.plain)
                        }
                    }
                }
            }
        }
    }

    private var conditions: some View {
        let L = Options.shared.layers["conditions"]
        let keys = more ? (L?.top ?? []) + (L?.more ?? []) : (L?.top ?? [])
        return VStack(alignment: .leading, spacing: 12) {
            Text(tr("ob.conditions.why")).foregroundColor(Theme.muted)
            if !store.consent {
                Card {
                    CardTitle("lock.fill", tr("ob.cons.title"))
                    ForEach(["a", "b", "c"], id: \.self) { Text("• " + tr("ob.cons." + $0)).font(.subheadline) }
                    Toggle(tr("ob.cons.check"), isOn: Binding(get: { store.consent }, set: { store.setConsent($0) })).accessibilityIdentifier("ob.consent")
                    Button(tr("ob.cons.prefer_not")) { go(step + 1) }.buttonStyle(QuietButtonStyle())
                }
                Text(tr("ob.cons.optional")).font(.footnote).foregroundColor(Theme.muted)
            } else {
                Text(tr("ob.cons.thanks")).font(.subheadline).foregroundColor(Theme.ok)
                chips("conditions", keys)
                Button { more.toggle() } label: { Label(more ? tr("ob.less") : tr("ob.more"), systemImage: more ? "chevron.up" : "plus") }.buttonStyle(QuietButtonStyle())
                Text(tr("ob.cons.revoke")).font(.footnote).foregroundColor(Theme.muted)
                Button(tr("ob.cons.withdraw")) { store.setConsent(false); draft.conditions = [] }.font(.footnote)
            }
        }
    }

    private var skin: some View {
        VStack(alignment: .leading, spacing: 12) {
            Text(tr("ob.skin.why")).foregroundColor(Theme.muted)
            chips("conditions", Options.shared.layers["conditions"]?.skin ?? [])
        }
    }

    private var payoff: some View {
        let n = draft.filterCount(consent: store.consent)
        return VStack(alignment: .leading, spacing: 12) {
            Text(tr("ob.payoff.why")).foregroundColor(Theme.muted)
            Text(n > 0 ? tr("ob.payoff.ready", ["n": String(n)]) : tr("ob.payoff.ready0")).font(.headline).foregroundColor(Theme.ok)
            Button { draft.done = true; store.profile = draft; store.showOnboarding = false; dismiss(); store.tab = .scan } label: { Label(tr("ob.payoff.scan"), systemImage: "barcode.viewfinder") }
                .buttonStyle(PrimaryButtonStyle()).accessibilityIdentifier("ob.scan")
            Button(tr("ob.payoff.save")) { finish() }.buttonStyle(QuietButtonStyle()).accessibilityIdentifier("ob.save")
        }
    }
}
