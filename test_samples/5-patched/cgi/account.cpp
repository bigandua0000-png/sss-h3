#include <fstream>
#include <iomanip>
#include <openssl/hmac.h>
#include <openssl/evp.h>
#include <filesystem>
#include <limits>

#include "cgi.h"

void print_hex(const unsigned char* data, size_t len) {
    std::ios_base::fmtflags f(std::cout.flags());
    std::cout << std::hex << std::setw(2) << std::setfill('0');
    for (size_t i = 0; i < len; ++i) {
        std::cout << (int)data[i];
    }
    std::cout.flags(f);
}

int main() {
    CGI cgi;

    const std::string& action = cgi.query["action"];
    const std::string& user = cgi.query["user"];

    // Validate action parameter
    if (action != "register" && action != "login") {
        cgi.text_response("Invalid action '" + action + "'", 400);
        return 0;
    }

    // Validate user parameter - prevent path traversal
    if (user.empty() || user.find("/") != std::string::npos || 
        user.find("..") != std::string::npos || user.length() > 256) {
        cgi.text_response("Invalid user '" + user + "'", 400);
        return 0;
    }

    std::ios::openmode mode;
    if (action == "register") {
        std::filesystem::create_directory("/opt/user");
        mode = std::ios::noreplace | std::ios::out;
    } else { // login
        mode = std::ios::in;
    }

    std::string secret = get_secret();

    // Construct safe file path
    std::filesystem::path base_dir("/opt/user");
    std::filesystem::path user_file = base_dir / user;
    
    // Ensure the file path stays within the base directory
    std::filesystem::path canonical_base = std::filesystem::canonical(base_dir);
    std::filesystem::path full_path = canonical_base / user;
    
    // Check for path traversal
    std::filesystem::path canonical_user_path;
    try {
        canonical_user_path = std::filesystem::canonical(full_path);
    } catch (...) {
        cgi.text_response("Invalid file path", 400);
        return 0;
    }
    
    if (canonical_user_path.string().find(canonical_base.string()) != 0) {
        cgi.text_response("Invalid file path", 400);
        return 0;
    }

    std::fstream f(user_file, mode);
    sandbox();

    if (!f.is_open()) {
        cgi.text_response(action == "register" ? "User already exists" : "User not found", 400);
        return 0;
    }
    
    if (action == "register") {
        std::string password;
        std::cin >> password;
        // Limit password length to prevent overflow
        if (password.length() > 4096) {
            cgi.text_response("Password too long", 400);
            f.close();
            return 0;
        }
        f << password << std::endl;
    } else { // login
        std::string password, expected;
        std::cin >> password;
        // Limit password length to prevent overflow
        if (password.length() > 4096) {
            cgi.text_response("Password too long", 400);
            f.close();
            return 0;
        }
        f >> expected;
        // Limit expected password length
        if (expected.length() > 4096) {
            cgi.text_response("Invalid user data", 400);
            f.close();
            return 0;
        }

        if (password != expected) {
            cgi.text_response("Invalid user or password", 400);
            f.close();
            return 0;
        }
    }

    unsigned char result[EVP_MAX_MD_SIZE];
    unsigned int result_len = 0;

    HMAC(
        EVP_sha256(),
        secret.data(), secret.size(),
        (const unsigned char *)user.data(), user.size(),
        result,
        &result_len
    );

    if (result_len == 0 || result_len > EVP_MAX_MD_SIZE) {
        cgi.text_response("Failed to compute auth token", 500);
        f.close();
        return 0;
    }

    std::cout << "Set-Cookie: user=" + user + "; Path=/\r\nSet-Cookie: auth=";
    print_hex(result, result_len);
    std::cout << "; Path=/\r\n\r\nSuccess";

    f.close();
    return 0;
}
