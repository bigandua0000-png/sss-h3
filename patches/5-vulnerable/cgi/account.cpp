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

    if (action.empty() || user.empty()) {
        cgi.text_response("Missing action or user parameter", 400);
        return 0;
    }

    std::ios::openmode mode;
    if (action == "register") {
        std::filesystem::create_directory("/opt/user");
        mode = std::ios::noreplace | std::ios::out;
    } else if (action == "login") {
        mode = std::ios::in;
    } else {
        cgi.text_response("Invalid action '" + action + "'", 400);
        return 0;
    }

    if (user.find("/") != std::string::npos || user.find("..") != std::string::npos) {
        cgi.text_response("Invalid user '" + user + "'", 400);
        return 0;
    }

    std::string secret = get_secret();

    std::string filename = "/opt/user/" + user;
    if (filename.length() > PATH_MAX) {
        cgi.text_response("Filename too long", 400);
        return 0;
    }

    std::fstream f(filename, mode);
    sandbox();

    if (!f.is_open()) {
        cgi.text_response(action == "register" ? "User already exists" : "User not found", 400);
        return 0;
    }
    
    if (action == "register") {
        std::string password;
        std::cin >> password;
        if (password.length() > 1024) {
            cgi.text_response("Password too long", 400);
            return 0;
        }
        f << password << std::endl;
    } else {
        std::string password, expected;
        std::cin >> password;
        if (password.length() > 1024) {
            cgi.text_response("Password too long", 400);
            return 0;
        }
        f >> expected;
        if (f.fail()) {
            cgi.text_response("Failed to read user data", 500);
            return 0;
        }

        if (password != expected) {
            cgi.text_response("Invalid user or password", 400);
            return 0;
        }
    }

    unsigned char result[EVP_MAX_MD_SIZE];
    unsigned int result_len = 0;

    if (HMAC(
        EVP_sha256(),
        secret.data(), secret.size(),
        (const unsigned char *)user.data(), user.size(),
        result,
        &result_len
    ) == nullptr) {
        cgi.text_response("Failed to compute auth token", 500);
        return 0;
    }

    std::cout << "Set-Cookie: user=" + user + "; Path=/\r\nSet-Cookie: auth=";
    print_hex(result, result_len);
    std::cout << "; Path=/\r\n\r\nSuccess";

    f.close();
}
