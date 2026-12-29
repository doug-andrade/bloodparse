# scripts/collect_release.sh fills in the version and the checksums. It goes to Formula/bloodparse.rb of the tap.
class Bloodparse < Formula
  desc "Text, tables and layout from PDF and Office files, as text, JSON or Markdown"
  homepage "https://github.com/doug-andrade/bloodparse"
  version "VERSION"
  license "Apache-2.0"

  bottle do
    root_url "https://github.com/doug-andrade/bloodparse/releases/download/vVERSION"
    sha256 cellar: :any_skip_relocation, arm64_sequoia: "SUM_BOTTLE"
  end

  on_macos do
    depends_on arch: :arm64
    depends_on macos: :sequoia

    on_arm do
      url "https://github.com/doug-andrade/bloodparse/releases/download/vVERSION/bloodparse-darwin-arm64.tar.gz"
      sha256 "SUM_MAC"
    end
  end

  on_linux do
    depends_on arch: :x86_64

    on_intel do
      url "https://github.com/doug-andrade/bloodparse/releases/download/vVERSION/bloodparse-linux-x64.tar.gz"
      sha256 "SUM_LINUX"
    end
  end

  def install
    libexec.install Dir["*"] # the program looks for PDFium beside itself
    bin.install_symlink libexec/"bloodparse"
  end

  test do
    assert_match version.to_s, shell_output("#{bin}/bloodparse --version")
    (testpath/"page.svg").write '<svg xmlns="http://www.w3.org/2000/svg" width="99" height="99"/>'
    system bin/"bloodparse", "parse", "--no-ocr", "page.svg" # loads PDFium
  end
end
