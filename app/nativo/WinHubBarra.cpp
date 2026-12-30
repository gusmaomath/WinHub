// Barra de tarefas transparente do WinHub.
//
// O Windows 11 desenha o fundo da barra dentro do Explorer. Esta DLL é carregada lá pela API de diagnóstico
// XAML da Microsoft (InitializeXamlDiagnosticsEx, xamlom.h), acha o fundo da barra e zera a opacidade dele.
//
// Quem manda é o WinHub: o fundo só fica invisível enquanto existir o evento cujo nome ele passa ao carregar.
// Se o WinHub fechar ou cair, o evento some e o fundo volta sozinho.
#include <windows.h>
#include <unknwn.h>
#include <ocidl.h>
#include <xamlom.h>
#undef GetCurrentTime
#include <winrt/Windows.Foundation.h>
#include <winrt/Windows.UI.Core.h>
#include <winrt/Windows.UI.Xaml.h>
#include <winrt/Windows.UI.Xaml.Media.h>

#include <atomic>
#include <map>
#include <memory>
#include <mutex>
#include <string>
#include <vector>

namespace wux = winrt::Windows::UI::Xaml;

// {7B1C4E2A-9D3F-4C61-A58E-2F1B6C0D9E47}: o mesmo valor está em area/barra_nativa.py
static const CLSID CLSID_WinHubBarra = {0x7b1c4e2a, 0x9d3f, 0x4c61, {0xa5, 0x8e, 0x2f, 0x1b, 0x6c, 0x0d, 0x9e, 0x47}};
static std::wstring g_evento;  // vem nos dados de inicialização: "evento|registro"

struct Fundo {
    winrt::weak_ref<wux::FrameworkElement> elemento;
    double original = 1.0;  // só mexidos na linha de interface do próprio elemento
    bool mudado = false;
};

static std::mutex g_trava;
static std::map<InstanceHandle, std::shared_ptr<Fundo>> g_fundos;
static HANDLE g_registro = INVALID_HANDLE_VALUE;
static std::atomic<int> g_linhas{0};

static void Registrar(const std::wstring& texto) {
    if (g_registro == INVALID_HANDLE_VALUE || g_linhas++ > 6000) return;
    std::wstring linha = texto + L"\r\n";
    int n = WideCharToMultiByte(CP_UTF8, 0, linha.c_str(), -1, nullptr, 0, nullptr, nullptr);
    if (n <= 1) return;
    std::string utf8(n, '\0');
    WideCharToMultiByte(CP_UTF8, 0, linha.c_str(), -1, &utf8[0], n, nullptr, nullptr);
    DWORD escrito = 0;
    WriteFile(g_registro, utf8.c_str(), static_cast<DWORD>(n - 1), &escrito, nullptr);
}

static bool Ligada() {
    HANDLE e = OpenEventW(SYNCHRONIZE, FALSE, g_evento.c_str());
    if (e) CloseHandle(e);
    return e != nullptr;
}

// Chamar somente na linha de interface do elemento.
static void Pintar(const wux::FrameworkElement& elemento, const std::shared_ptr<Fundo>& fundo, bool ligada) {
    try {
        if (ligada) {
            if (!fundo->mudado) {
                double atual = elemento.Opacity();
                fundo->original = atual > 0.0 ? atual : 1.0;  // já invisível: o normal é 1
                fundo->mudado = true;
            }
            if (elemento.Opacity() != 0.0) elemento.Opacity(0.0);
        } else if (fundo->mudado) {
            elemento.Opacity(fundo->original);
            fundo->mudado = false;
        }
    } catch (...) {
    }
}

static bool DentroDoFundoDaBarra(const wux::FrameworkElement& elemento) {
    wux::DependencyObject atual = elemento;
    for (int i = 0; i < 6 && atual; i++) {
        atual = wux::Media::VisualTreeHelper::GetParent(atual);
        if (!atual) break;
        std::wstring classe{winrt::get_class_name(atual)};
        if (classe.find(L"TaskbarBackground") != std::wstring::npos) return true;
    }
    return false;
}

static DWORD WINAPI Vigiar(void*) {
    try {
        winrt::init_apartment();
        for (;;) {
            Sleep(400);
            bool ligada = Ligada();
            std::vector<std::shared_ptr<Fundo>> fundos;
            {
                std::lock_guard<std::mutex> guarda(g_trava);
                for (auto& par : g_fundos) fundos.push_back(par.second);
            }
            for (auto& fundo : fundos) {
                try {
                    auto elemento = fundo->elemento.get();
                    if (!elemento) continue;
                    elemento.Dispatcher().RunAsync(winrt::Windows::UI::Core::CoreDispatcherPriority::Normal,
                                                   [elemento, fundo, ligada]() { Pintar(elemento, fundo, ligada); });
                } catch (...) {
                }
            }
        }
    } catch (...) {
    }
    return 0;
}

struct Tap : winrt::implements<Tap, IObjectWithSite, IVisualTreeServiceCallback2, winrt::non_agile> {
    winrt::com_ptr<IXamlDiagnostics> diagnostico;

    HRESULT __stdcall SetSite(IUnknown* site) noexcept override {
        if (!site) return S_OK;
        try {
            winrt::com_ptr<IUnknown> objeto;
            objeto.copy_from(site);
            diagnostico = objeto.as<IXamlDiagnostics>();
            BSTR dados = nullptr;
            if (SUCCEEDED(diagnostico->GetInitializationData(&dados)) && dados) {
                std::wstring tudo = dados;
                SysFreeString(dados);
                size_t corte = tudo.find(L'|');
                if (corte != std::wstring::npos) {
                    g_evento = tudo.substr(0, corte);
                    g_registro = CreateFileW(tudo.substr(corte + 1).c_str(), FILE_APPEND_DATA, FILE_SHARE_READ, nullptr,
                                             OPEN_ALWAYS, 0, nullptr);
                }
            }
            Registrar(L"carregada no processo " + std::to_wstring(GetCurrentProcessId()));
            wchar_t marca[64];
            wsprintfW(marca, L"Local\\WinHubBarraCarregada-%lu", GetCurrentProcessId());
            CreateEventW(nullptr, TRUE, TRUE, marca);  // fica aberto enquanto o Explorer viver
            AddRef();
            // pedir a árvore daqui mesmo travaria o Explorer: vai em outra linha
            HANDLE linha = CreateThread(nullptr, 0, [](void* eu) -> DWORD {
                auto tap = static_cast<Tap*>(eu);
                try {
                    auto servico = tap->diagnostico.as<IVisualTreeService3>();
                    HRESULT r = servico->AdviseVisualTreeChange(static_cast<IVisualTreeServiceCallback2*>(tap));
                    Registrar(L"acompanhando a arvore: " + std::to_wstring(r));
                } catch (...) {
                    Registrar(L"sem acesso a arvore visual");
                }
                return 0;
            }, this, 0, nullptr);
            if (linha) CloseHandle(linha);
            HANDLE vigia = CreateThread(nullptr, 0, Vigiar, nullptr, 0, nullptr);
            if (vigia) CloseHandle(vigia);
        } catch (...) {
            return E_FAIL;
        }
        return S_OK;
    }

    HRESULT __stdcall GetSite(REFIID iid, void** saida) noexcept override {
        return diagnostico ? diagnostico->QueryInterface(iid, saida) : E_FAIL;
    }

    HRESULT __stdcall OnVisualTreeChange(ParentChildRelation relacao, VisualElement elemento, VisualMutationType tipo) noexcept override {
        try {
            if (tipo == Remove) {
                std::lock_guard<std::mutex> guarda(g_trava);
                g_fundos.erase(elemento.Handle);
                return S_OK;
            }
            std::wstring nome = elemento.Name ? elemento.Name : L"";
            std::wstring classe = elemento.Type ? elemento.Type : L"";
            bool candidato = nome == L"BackgroundFill" || nome == L"BackgroundStroke";
            Registrar(std::to_wstring(elemento.Handle) + L" < " + std::to_wstring(relacao.Parent) + L"  " + classe + L"  #" + nome);
            if (!candidato) return S_OK;
            winrt::Windows::Foundation::IInspectable objeto;
            winrt::check_hresult(diagnostico->GetIInspectableFromHandle(
                elemento.Handle, reinterpret_cast<::IInspectable**>(winrt::put_abi(objeto))));
            auto quadro = objeto.try_as<wux::FrameworkElement>();
            if (!quadro || !DentroDoFundoDaBarra(quadro)) return S_OK;
            auto fundo = std::make_shared<Fundo>();
            fundo->elemento = winrt::make_weak(quadro);
            {
                std::lock_guard<std::mutex> guarda(g_trava);
                g_fundos[elemento.Handle] = fundo;
            }
            Registrar(L"fundo da barra encontrado: " + nome);
            Pintar(quadro, fundo, Ligada());
        } catch (...) {
            Registrar(L"erro ao olhar um elemento");
        }
        return S_OK;
    }

    HRESULT __stdcall OnElementStateChanged(InstanceHandle, VisualElementState, LPCWSTR) noexcept override {
        return S_OK;
    }
};

struct Fabrica : winrt::implements<Fabrica, IClassFactory> {
    HRESULT __stdcall CreateInstance(IUnknown* externo, REFIID iid, void** saida) noexcept override {
        if (externo) return CLASS_E_NOAGGREGATION;
        try {
            return winrt::make<Tap>().as(iid, saida);
        } catch (...) {
            return E_FAIL;
        }
    }
    HRESULT __stdcall LockServer(BOOL) noexcept override { return S_OK; }
};

extern "C" HRESULT __stdcall DllGetClassObject(REFCLSID clsid, REFIID iid, void** saida) {
    if (clsid != CLSID_WinHubBarra) return CLASS_E_CLASSNOTAVAILABLE;
    try {
        return winrt::make<Fabrica>().as(iid, saida);
    } catch (...) {
        return E_FAIL;
    }
}

extern "C" HRESULT __stdcall DllCanUnloadNow() {
    return S_FALSE;  // há linhas rodando aqui dentro: só sai quando o Explorer reiniciar
}
