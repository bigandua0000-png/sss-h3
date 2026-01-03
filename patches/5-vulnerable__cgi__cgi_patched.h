#include <assert.h>
#include <grp.h>
#include <sys/resource.h>
#include <unistd.h>

#include <cstring>
#include <iostream>
#include <map>
#include <string>
#include <sstream>
#include <fstream>
#include <iomanip>
#include <openssl/hmac.h>
#include <openssl/evp.h>
#include <memory>

class CGI {
   public:
	std::map<std::string, std::string> query;
	std::map<std::string, std::string> cookies;

	CGI() {
		parse_query();
		parse_cookies();
	}

	void text_response(const std::string &text, int status = 200) const {
		std::cout << "Status: " << status << "\r\nContent-Type: text/plain\r\n\r\n" << text;
		exit(0);
	}

   private:
	void parse_query() {
		const char* query_string = getenv("QUERY_STRING");
		if (!query_string) {
			return;
		}

		std::string query_str(query_string);
		size_t pos = 0;
		size_t next_pos;
		std::string token;
		
		while ((next_pos = query_str.find('&', pos)) != std::string::npos) {
			token = query_str.substr(pos, next_pos - pos);
			size_t eq_pos = token.find('=');
			if (eq_pos != std::string::npos) {
				std::string key = token.substr(0, eq_pos);
				std::string value = token.substr(eq_pos + 1);
				query[key] = value;
			} else {
				query[token] = "";
			}
			pos = next_pos + 1;
		}
		
		token = query_str.substr(pos);
		size_t eq_pos = token.find('=');
		if (eq_pos != std::string::npos) {
			std::string key = token.substr(0, eq_pos);
			std::string value = token.substr(eq_pos + 1);
			query[key] = value;
		} else {
			query[token] = "";
		}
	}

	void parse_cookies() {
		const char* cookie_string = getenv("HTTP_COOKIE");
		if (!cookie_string) {
			return;
		}
		
		std::string cookie_str(cookie_string);
		size_t pos = 0;
		size_t next_pos;
		std::string token;
		
		while ((next_pos = cookie_str.find(';', pos)) != std::string::npos) {
			token = cookie_str.substr(pos, next_pos - pos);
			
			size_t start = token.find_first_not_of(' ');
			if (start != std::string::npos) {
				token = token.substr(start);
			}
			
			size_t eq_pos = token.find('=');
			if (eq_pos != std::string::npos) {
				std::string key = token.substr(0, eq_pos);
				size_t end = key.find_last_not_of(' ');
				if (end != std::string::npos) {
					key = key.substr(0, end + 1);
				}
				
				std::string value = token.substr(eq_pos + 1);
				start = value.find_first_not_of(' ');
				if (start != std::string::npos) {
					value = value.substr(start);
				}
				end = value.find_last_not_of(' ');
				if (end != std::string::npos) {
					value = value.substr(0, end + 1);
				}
				
				cookies[key] = value;
			} else {
				size_t end = token.find_last_not_of(' ');
				if (end != std::string::npos) {
					token = token.substr(0, end + 1);
				}
				cookies[token] = "";
			}
			pos = next_pos + 1;
		}
		
		token = cookie_str.substr(pos);
		size_t start = token.find_first_not_of(' ');
		if (start != std::string::npos) {
			token = token.substr(start);
		}
		
		size_t eq_pos = token.find('=');
		if (eq_pos != std::string::npos) {
			std::string key = token.substr(0, eq_pos);
			size_t end = key.find_last_not_of(' ');
			if (end != std::string::npos) {
				key = key.substr(0, end + 1);
			}
			
			std::string value = token.substr(eq_pos + 1);
			start = value.find_first_not_of(' ');
			if (start != std::string::npos) {
				value = value.substr(start);
			}
			end = value.find_last_not_of(' ');
			if (end != std::string::npos) {
				value = value.substr(0, end + 1);
			}
			
			cookies[key] = value;
		} else {
			size_t end = token.find_last_not_of(' ');
			if (end != std::string::npos) {
				token = token.substr(0, end + 1);
			}
			cookies[token] = "";
		}
	}
};

inline void sandbox() {
	if (!getenv("SANDBOX")) {
		return;
	}

	uid_t uid;
	FILE *rand = fopen("/dev/urandom", "r");
	if (!rand) {
		perror("fopen");
		exit(1);
	}
	
	size_t read_bytes = fread(&uid, sizeof(uid), 1, rand);
	fclose(rand);
	
	if (read_bytes != 1) {
		perror("fread");
		exit(1);
	}

	if (setgroups(0, NULL) != 0) {
		perror("setgroups");
		exit(1);
	}
	if (setresgid(uid, uid, uid) != 0) {
		perror("setresgid");
		exit(1);
	}
	if (setresuid(uid, uid, uid) != 0) {
		perror("setresuid");
		exit(1);
	}

	struct rlimit proc_lim = {
		.rlim_cur = 50,
		.rlim_max = 50,
	};
	if (setrlimit(RLIMIT_NPROC, &proc_lim) != 0) {
		perror("setrlimit RLIMIT_NPROC");
		exit(1);
	}
	struct rlimit cpu_lim = {
		.rlim_cur = 10,
		.rlim_max = 10,
	};
	if (setrlimit(RLIMIT_CPU, &cpu_lim) != 0) {
		perror("setrlimit RLIMIT_CPU");
		exit(1);
	}
}

inline std::string get_secret() {
	{
		std::ofstream fsecret("/opt/secret", std::ios::noreplace);
		if (fsecret.is_open()) {
			fsecret.close();
			uid_t real, effective, saved;
			if (getresuid(&real, &effective, &saved) != 0) {
				perror("getresuid");
				exit(1);
			}
			if (setresuid(effective, effective, effective) != 0) {
				perror("setresuid");
				exit(1);
			}
			
			int ret = system("head -c 32 /dev/urandom | xxd -p -c 32 > /opt/secret");
			if (ret != 0) {
				perror("system");
				exit(1);
			}
			
			if (setresuid(real, effective, saved) != 0) {
				perror("setresuid");
				exit(1);
			}
		}
	}

	std::ifstream fsecret("/opt/secret");
	if (!fsecret.is_open()) {
		perror("fopen /opt/secret");
		exit(1);
	}
	std::string secret;
	fsecret >> secret;
	fsecret.close();

	return secret;
}

inline const std::string& auth(const CGI& cgi) {
	if (cgi.cookies.count("user") == 0 || cgi.cookies.count("auth") == 0) {
		cgi.text_response("Not logged in", 400);
	}
	
	const std::string& user = cgi.cookies.at("user");

	if (user.find("/") != std::string::npos) {
		cgi.text_response("Invalid user '" + user + "'", 400);
	}

	std::string secret = get_secret();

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
	}

	std::ostringstream expected;
	expected << std::hex << std::setw(2) << std::setfill('0');
    for (size_t i = 0; i < result_len; ++i) {
		expected << static_cast<int>(result[i]);
    }

	if (expected.str() != cgi.cookies.at("auth")) {
		cgi.text_response("Not authenticated", 400);
	}

	return user;
}
